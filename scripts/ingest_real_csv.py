#!/usr/bin/env python3
"""Ingest a user-provided clinical CSV into the repo schema.

  PYTHONPATH=. python scripts/ingest_real_csv.py --input cohort.csv --out data/processed/cohort.csv
  PYTHONPATH=. python scripts/ingest_real_csv.py --input heart.csv --format tabular --out data/processed/heart.csv
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from preprocessing.data_source import DataSourceError
from preprocessing.real_data import ingest_clinical_csv


def main() -> int:
    p = argparse.ArgumentParser(description="Validate and normalize a clinical CSV for training/benchmark.")
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--out", type=Path, default=Path("data/processed/cohort.csv"))
    p.add_argument("--format", choices=["longitudinal", "tabular"], default="longitudinal")
    p.add_argument("--source-type", default="byo", help="byo | mimic | omop | fhir")
    args = p.parse_args()
    try:
        meta = ingest_clinical_csv(
            args.input,
            args.out,
            data_format=args.format,
            source_type=args.source_type,
        )
    except (DataSourceError, FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(meta, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
