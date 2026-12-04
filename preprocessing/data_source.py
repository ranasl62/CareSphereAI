"""Resolve clinical data sources without mixing synthetic and real modes."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from utils.config import (
    DEFAULT_EHR_LONGITUDINAL_CSV,
    PROJECT_ROOT,
    env_data_format,
    env_data_mode,
    env_data_path,
    env_public_dataset,
    resolve_training_data_path,
)

VALID_MODES = ("synthetic", "demo", "real", "public")
VALID_SOURCE_TYPES = (
    "synthetic",
    "demo",
    "byo",
    "uci_heart",
    "pima_diabetes",
    "mimic",
    "omop",
    "fhir",
)

_SYNTHETIC_MARKERS = (
    "data/demo/",
    "data/raw/ehr_data.csv",
    "data/raw/sample_ehr.csv",
    "paper_synthetic",
    "sample_ehr.csv",
    "teaching_leaky_contrast",
)


class DataSourceError(FileNotFoundError):
    """Raised when a requested data mode cannot be satisfied honestly."""


@dataclass
class DataSource:
    mode: str
    source_type: str
    path: Path
    data_format: str
    label: str
    notes: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def public_dict(self) -> dict[str, Any]:
        try:
            rel = str(self.path.relative_to(PROJECT_ROOT))
        except ValueError:
            rel = str(self.path)
        return {
            "mode": self.mode,
            "source_type": self.source_type,
            "path": rel,
            "data_format": self.data_format,
            "label": self.label,
            "notes": list(self.notes),
            "extra": dict(self.extra),
            "is_real": self.mode == "real",
            "is_public": self.mode == "public",
            "is_synthetic": self.mode in ("synthetic", "demo"),
        }


def is_bundled_synthetic_path(path: str | Path) -> bool:
    text = str(path).replace("\\", "/")
    try:
        rel = str(Path(path).resolve().relative_to(PROJECT_ROOT)).replace("\\", "/")
        text = rel
    except Exception:
        pass
    return any(m in text for m in _SYNTHETIC_MARKERS)


def _real_data_help() -> str:
    return (
        "Real EHR data was requested but is not available.\n"
        "Set EHR_DATA_PATH to a CSV that matches the schema in DATA_GUIDE.md, then:\n"
        "  PYTHONPATH=. python scripts/ingest_real_csv.py --input \"$EHR_DATA_PATH\" "
        "--out data/processed/cohort.csv --format longitudinal\n"
        "  ehr-ai benchmark --mode real --data data/processed/cohort.csv\n"
        "Credentialed MIMIC-IV: export a longitudinal CSV (see docs/mimic_extract_splits_runbook.md).\n"
        "Public (no DUA) tabular datasets:\n"
        "  ehr-ai benchmark --mode public --dataset uci_heart\n"
        "  ehr-ai benchmark --mode public --dataset pima_diabetes\n"
        "Software-verification (bundled synthetic, labeled as such):\n"
        "  ehr-ai benchmark --mode synthetic --config config/benchmark.yaml"
    )


def _normalize_mode(mode: str | None) -> str:
    m = (mode or env_data_mode() or "synthetic").strip().lower()
    if m == "demo":
        m = "synthetic"
    if m not in VALID_MODES:
        raise DataSourceError(f"Unknown data mode {m!r}. Expected one of {VALID_MODES}.")
    return m


def _resolve_path(path: str | Path | None) -> Path | None:
    raw = str(path).strip() if path else env_data_path()
    if not raw:
        return None
    return resolve_training_data_path(raw)


def resolve_data_source(
    *,
    mode: str | None = None,
    path: str | Path | None = None,
    data_format: str | None = None,
    source_type: str | None = None,
    public_dataset: str | None = None,
    fallback_path: str | Path | None = None,
    download: bool = True,
) -> DataSource:
    """
    Resolve a data source for train/benchmark.

    ``mode=real`` never falls back to bundled demo/synthetic files.
    ``mode=synthetic`` always tags the result as synthetic/demo.
    """
    resolved_mode = _normalize_mode(mode)
    fmt = (data_format or env_data_format() or "longitudinal").strip().lower()
    if fmt not in ("longitudinal", "tabular"):
        raise DataSourceError(f"Unknown data format {fmt!r}.")

    if resolved_mode == "public":
        from preprocessing.public_datasets import load_public_dataset

        name = (public_dataset or env_public_dataset() or "uci_heart").strip().lower()
        df_path, meta = load_public_dataset(name, download=download)
        return DataSource(
            mode="public",
            source_type=str(meta.get("source_type") or name),
            path=df_path,
            data_format=str(meta.get("data_format") or "tabular"),
            label="public dataset (not hospital EHR; not a clinical result)",
            notes=list(meta.get("notes") or []),
            extra=meta,
        )

    if resolved_mode == "real":
        candidate = _resolve_path(path)
        if candidate is None or not candidate.is_file():
            raise DataSourceError(_real_data_help())
        if is_bundled_synthetic_path(candidate):
            raise DataSourceError(
                "Refusing to treat bundled demo/synthetic files as real data. "
                "Point EHR_DATA_PATH at your extract, or use --mode synthetic / --mode public.\n"
                + _real_data_help()
            )
        st = (source_type or "byo").strip().lower()
        if st in ("synthetic", "demo"):
            raise DataSourceError(
                "mode=real cannot be combined with source_type=synthetic/demo."
            )
        if st not in VALID_SOURCE_TYPES:
            st = "byo"
        return DataSource(
            mode="real",
            source_type=st,
            path=candidate,
            data_format=fmt,
            label="user-provided real extract (governance is the caller's responsibility)",
            notes=["Never commit PHI. Confirm IRB/DUA before sharing artifacts."],
        )

    candidate = _resolve_path(path)
    notes: list[str] = []
    if candidate is None or not candidate.is_file():
        fb = fallback_path or DEFAULT_EHR_LONGITUDINAL_CSV
        candidate = resolve_training_data_path(fb)
        notes.append(f"Requested path missing; using fallback {candidate}.")
    if candidate is None or not candidate.is_file():
        raise DataSourceError(
            f"Synthetic/demo CSV not found at {path!s}. Expected bundled files under data/demo/."
        )
    st = (source_type or ("demo" if "data/demo" in str(candidate) else "synthetic")).strip().lower()
    if st not in ("synthetic", "demo"):
        st = "synthetic"
        notes.append("Overrode source_type to 'synthetic' because mode is synthetic.")
    return DataSource(
        mode="synthetic",
        source_type=st,
        path=candidate,
        data_format=fmt,
        label="bundled synthetic/demo — software verification only, not clinical performance",
        notes=notes,
    )


def require_source_honesty(source: DataSource) -> None:
    """Fail closed if a real-mode source still points at bundled fixtures."""
    if source.mode == "real" and is_bundled_synthetic_path(source.path):
        raise DataSourceError("Real-mode source still points at bundled synthetic data.")
    if source.mode in ("synthetic", "demo") and source.source_type not in ("synthetic", "demo"):
        raise DataSourceError("Synthetic mode must keep source_type synthetic or demo.")


def data_mode_banner(source: DataSource) -> str:
    if source.mode in ("synthetic", "demo"):
        return (
            "*** DATA MODE: synthetic/demo — metrics are software verification, "
            "not clinical performance ***"
        )
    if source.mode == "public":
        return (
            f"*** DATA MODE: public ({source.source_type}) — open research table, "
            "not a hospital EHR extract ***"
        )
    return f"*** DATA MODE: real ({source.source_type}) — {source.path} ***"
