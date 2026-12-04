"""Filesystem model registry with checksum gate + one-step rollback."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from training.manifest import sha256_file
from utils.config import MODEL_PATH, REPORTS_DIR
from utils.json_safe import json_safe

REGISTRY_DIR = REPORTS_DIR / "registry"
REGISTRY_INDEX = REGISTRY_DIR / "registry.json"
ACTIVE_BACKUP = REGISTRY_DIR / "active_backup"


def _read_index() -> dict[str, Any]:
    if not REGISTRY_INDEX.is_file():
        return {"entries": [], "active_run_id": None, "active_sha256": None}
    try:
        data = json.loads(REGISTRY_INDEX.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("entries", [])
            return data
    except Exception:
        pass
    return {"entries": [], "active_run_id": None, "active_sha256": None}


def _write_index(data: dict[str, Any]) -> None:
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY_INDEX.write_text(
        json.dumps(json_safe(data), indent=2),
        encoding="utf-8",
    )


def verify_artifact_checksum(path: Path, expected_sha256: str | None = None) -> str:
    """Return sha256; raise if expected provided and mismatches."""
    if not path.is_file():
        raise FileNotFoundError(f"artifact missing: {path}")
    digest = sha256_file(path)
    if expected_sha256 and digest.lower() != expected_sha256.lower():
        raise ValueError(
            f"Checksum mismatch for {path.name}: got {digest[:12]}… "
            f"expected {expected_sha256[:12]}…"
        )
    return digest


def _backup_active_model() -> dict[str, Any] | None:
    from utils.config import PROJECT_ROOT

    model = Path(MODEL_PATH)
    if not model.is_file():
        return None
    ACTIVE_BACKUP.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = ACTIVE_BACKUP / f"model_{stamp}.pkl"
    shutil.copy2(model, dest)
    digest = sha256_file(dest)
    try:
        rel = str(dest.resolve().relative_to(PROJECT_ROOT.resolve()))
    except ValueError:
        rel = str(dest)
    return {
        "path": rel,
        "sha256": digest,
        "backed_up_at": datetime.now(timezone.utc).isoformat(),
    }


def record_promotion(
    *,
    run_id: str,
    model_path: Path,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    """Checksum gate + backup previous active model + append registry entry."""
    digest = verify_artifact_checksum(model_path, expected_sha256)
    previous = _backup_active_model()
    index = _read_index()
    entry = {
        "run_id": run_id,
        "sha256": digest,
        "promoted_at": datetime.now(timezone.utc).isoformat(),
        "previous_backup": previous,
    }
    entries = list(index.get("entries") or [])
    entries.append(entry)
    index["entries"] = entries[-50:]
    index["active_run_id"] = run_id
    index["active_sha256"] = digest
    index["previous"] = previous
    _write_index(index)
    return entry


def registry_status() -> dict[str, Any]:
    index = _read_index()
    active = Path(MODEL_PATH)
    live_sha = sha256_file(active) if active.is_file() else None
    return {
        "present": True,
        "model_path": str(MODEL_PATH),
        "model_file_present": active.is_file(),
        "live_sha256": live_sha,
        "active_run_id": index.get("active_run_id"),
        "active_sha256": index.get("active_sha256"),
        "checksum_matches_registry": (
            live_sha is not None
            and index.get("active_sha256") is not None
            and live_sha.lower() == str(index.get("active_sha256")).lower()
        ),
        "can_rollback": bool((index.get("previous") or {}).get("path")),
        "entries": list(index.get("entries") or [])[-10:],
        "registry_index": "reports/registry/registry.json",
    }


def rollback_active() -> dict[str, Any]:
    """Restore the previous active model backup (one step)."""
    index = _read_index()
    prev = index.get("previous") or {}
    path_str = prev.get("path")
    if not path_str:
        raise FileNotFoundError("No previous model backup to roll back to")
    from utils.config import PROJECT_ROOT

    backup = Path(path_str)
    if not backup.is_absolute():
        backup = PROJECT_ROOT / backup
    if not backup.is_file():
        raise FileNotFoundError(f"Backup missing: {path_str}")

    # Backup current before overwrite
    current_backup = _backup_active_model()
    shutil.copy2(backup, MODEL_PATH)
    digest = sha256_file(Path(MODEL_PATH))

    # Swap previous pointer to what we just replaced
    index["previous"] = current_backup
    index["active_sha256"] = digest
    index["active_run_id"] = f"rollback:{prev.get('sha256', '')[:8]}"
    entries = list(index.get("entries") or [])
    entries.append(
        {
            "run_id": index["active_run_id"],
            "sha256": digest,
            "promoted_at": datetime.now(timezone.utc).isoformat(),
            "rollback_from": path_str,
            "previous_backup": current_backup,
        }
    )
    index["entries"] = entries[-50:]
    _write_index(index)

    from openhealth.events import emit

    emit("model_rollback", "Rolled back active model to previous backup", path=path_str)
    return {
        "restored_from": path_str,
        "model_path": str(MODEL_PATH),
        "sha256": digest,
        "active_run_id": index["active_run_id"],
    }
