"""Reviewable data-ops audit log (import / delete / promote).

Complements the UI event ring (`events.jsonl`) with a durable, filterable
compliance-oriented log under ``reports/data_ops_audit.jsonl``.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from utils.config import REPORTS_DIR

AUDIT_PATH = REPORTS_DIR / "data_ops_audit.jsonl"

_DATA_OPS_KINDS = frozenset(
    {
        "dataset_imported",
        "dataset_deleted",
        "dataset_registered",
        "run_promoted",
        "model_promoted",
    }
)


def append_data_audit(
    kind: str,
    message: str,
    *,
    actor: str = "anonymous",
    **extra: Any,
) -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "message": message,
        "actor": actor,
        "category": "data_ops",
        **extra,
    }
    with AUDIT_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, default=str) + "\n")
    try:
        from openhealth.events import emit

        emit(kind, message, actor=actor, category="data_ops", **extra)
    except Exception:
        pass
    return row


def recent_data_audit(
    limit: int = 100,
    *,
    kinds: set[str] | None = None,
) -> list[dict[str, Any]]:
    if not AUDIT_PATH.is_file():
        return []
    lines = AUDIT_PATH.read_text(encoding="utf-8").splitlines()
    allowed = kinds or _DATA_OPS_KINDS
    out: list[dict[str, Any]] = []
    for line in lines:
        try:
            row = json.loads(line)
        except Exception:
            continue
        if row.get("kind") in allowed or row.get("category") == "data_ops":
            out.append(row)
    return out[-max(1, min(limit, 2000)) :]


def actor_from_api_key(api_key: str | None) -> str:
    """Stable non-secret actor label from configured API key (or anonymous)."""
    if not api_key:
        return "anonymous"
    import hashlib

    digest = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:10]
    return f"key:{digest}"
