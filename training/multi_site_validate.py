"""Multi-site external validation protocol helper (research, not clinical)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from training.external_validate import external_validate, schema_hash_from_artifact
from utils.config import PROJECT_ROOT, REPORTS_DIR
from utils.json_safe import json_safe


def validate_site(
    *,
    artifact_path: Path,
    data_path: Path,
    site_id: str,
    data_format: str = "longitudinal",
    label_col: str | None = None,
    frozen_schema_hash: str | None = None,
) -> dict[str, Any]:
    live_hash = schema_hash_from_artifact(artifact_path)
    if frozen_schema_hash and live_hash.lower() != frozen_schema_hash.lower():
        raise ValueError(
            f"site {site_id}: schema hash mismatch "
            f"(frozen={frozen_schema_hash[:12]}… live={live_hash[:12]}…)"
        )
    report = external_validate(
        artifact_path=artifact_path,
        data_path=data_path,
        data_format=data_format,
        label_col=label_col,
    )
    report["site_id"] = site_id
    report["schema_hash"] = live_hash
    report["frozen_schema_hash"] = frozen_schema_hash or live_hash
    report["schema_hash_matched"] = True
    return report


def multi_site_validate(
    *,
    artifact_path: Path,
    sites: list[dict[str, Any]],
    data_format: str = "longitudinal",
    label_col: str | None = None,
    freeze_schema: bool = True,
) -> dict[str, Any]:
    """Score the same frozen artifact on multiple site CSVs.

    Each site dict: ``{site_id, path}`` (path project-relative or absolute).
    """
    if not sites:
        raise ValueError("sites list is empty")
    if not artifact_path.is_file():
        raise FileNotFoundError(f"model artifact missing: {artifact_path}")

    frozen = schema_hash_from_artifact(artifact_path) if freeze_schema else None
    site_reports: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for raw in sites:
        site_id = str(raw.get("site_id") or "").strip()
        path_str = str(raw.get("path") or "").strip()
        if not site_id or not path_str:
            raise ValueError("each site requires site_id and path")
        data_path = Path(path_str)
        if not data_path.is_absolute():
            data_path = PROJECT_ROOT / data_path
        try:
            site_reports.append(
                validate_site(
                    artifact_path=artifact_path,
                    data_path=data_path,
                    site_id=site_id,
                    data_format=str(raw.get("data_format") or data_format),
                    label_col=raw.get("label_col") or label_col,
                    frozen_schema_hash=frozen,
                )
            )
        except Exception as e:
            errors.append({"site_id": site_id, "error": str(e)})

    summary_rows = []
    for r in site_reports:
        metrics = r.get("metrics") or {}
        summary_rows.append(
            {
                "site_id": r["site_id"],
                "n_samples": r.get("n_samples"),
                "label_prevalence": r.get("label_prevalence"),
                "roc_auc": metrics.get("roc_auc"),
                "average_precision": metrics.get("average_precision")
                or metrics.get("pr_auc"),
                "brier": metrics.get("brier"),
                "schema_hash": r.get("schema_hash"),
            }
        )

    return {
        "kind": "multi_site_external_validation",
        "artifact": str(artifact_path.resolve()),
        "frozen_schema_hash": frozen,
        "n_sites_ok": len(site_reports),
        "n_sites_failed": len(errors),
        "sites": site_reports,
        "errors": errors,
        "summary_table": summary_rows,
        "disclaimer": (
            "Research multi-site hold-out protocol helper — not regulatory "
            "multi-center clinical validation."
        ),
    }


def write_multi_site_report(report: dict[str, Any], *, run_dir: Path | None = None) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    shared = REPORTS_DIR / "multi_site_validation_report.json"
    payload = json.dumps(json_safe(report), indent=2)
    shared.write_text(payload, encoding="utf-8")
    if run_dir is not None:
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "multi_site_validation_report.json").write_text(payload, encoding="utf-8")
    return shared
