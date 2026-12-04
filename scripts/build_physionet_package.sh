#!/usr/bin/env bash
# Build a lean PhysioNet software deposit from the current git tree.
# Excludes venvs, node_modules, model weights, local zips, PHI paths, and test noise.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VERSION="${PACKAGE_VERSION:-}"
if [[ -z "${VERSION}" ]]; then
  VERSION="$(python3 - <<'PY'
from pathlib import Path
import re
text = Path("setup.py").read_text(encoding="utf-8")
m = re.search(r'version\s*=\s*["\']([^"\']+)["\']', text)
print(m.group(1) if m else "1.0.0")
PY
)"
fi

NAME="ehr-risk-framework"
STAMP="$(date -u +%Y%m%d)"
OUT_DIR="${ROOT}/dist/physionet"
STAGE="${OUT_DIR}/.stage/${NAME}-v${VERSION}"
ARCHIVE_BASE="${NAME}-v${VERSION}-physionet-${STAMP}"
ZIP_PATH="${OUT_DIR}/${ARCHIVE_BASE}.zip"
TAR_PATH="${OUT_DIR}/${ARCHIVE_BASE}.tar.gz"
MANIFEST="${OUT_DIR}/${ARCHIVE_BASE}.MANIFEST.txt"
SHAFILE="${OUT_DIR}/${ARCHIVE_BASE}.sha256"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "error: must run inside a git repository" >&2
  exit 1
fi

COMMIT="$(git rev-parse --short HEAD)"
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
TRACKED_COUNT="$(git ls-files | wc -l | tr -d ' ')"

echo "==> PhysioNet package v${VERSION} (${COMMIT} on ${BRANCH}, ${TRACKED_COUNT} tracked files)"

rm -rf "${OUT_DIR}/.stage"
mkdir -p "${STAGE}"

# Prefer committed tree so the deposit matches a reproducible revision.
git archive --format=tar HEAD | tar -x -C "${STAGE}"

# Overlay local (possibly uncommitted) packaging / version files so deposits match
# the working-tree release version without requiring a commit first.
OVERLAY_FILES=(
  setup.py
  openhealth/__init__.py
  CITATION.cff
  CHANGELOG.md
  README.md
  .zenodo.json
  tests/test_version.py
  PHYSIONET.md
  docs/physionet_submission.md
  docs/citing_and_doi.md
  scripts/build_physionet_package.sh
)
for extra in "${OVERLAY_FILES[@]}"; do
  if [[ -f "${ROOT}/${extra}" ]]; then
    mkdir -p "${STAGE}/$(dirname "${extra}")"
    cp -a "${ROOT}/${extra}" "${STAGE}/${extra}"
  fi
done

# Remove noise / non-distributables that may still be tracked.
REMOVE_PATHS=(
  .coverage
  coverage-api.json
  model.pkl
  ehr-risk-framework.zip
  .env
  docker-compose.override.yml
)
for rel in "${REMOVE_PATHS[@]}"; do
  rm -rf "${STAGE}/${rel}"
done

# Never ship secrets or runtime state if present.
find "${STAGE}" \( \
  -name '.env' -o \
  -name '*.pkl' -o \
  -name '__pycache__' -o \
  -name '.pytest_cache' -o \
  -name 'node_modules' -o \
  -name '.angular' \
\) -prune -exec rm -rf {} + 2>/dev/null || true

# Drop empty uploads/processed trees content (keep .gitkeep layout if present).
find "${STAGE}/data/processed" "${STAGE}/data/uploads" -type f ! -name '.gitkeep' -delete 2>/dev/null || true

# Sanity: refuse bulk restricted-looking data files (docs that mention MIMIC are fine).
SUSPECT="$(find "${STAGE}" -type f \( \
  -iname '*mimic*extract*.csv' -o \
  -iname '*mimic*extract*.parquet' -o \
  -iname '*mimic*extract*.feather' -o \
  -iname '*patient*phi*.csv' -o \
  -path '*/data/*/*mimic*' \
\) 2>/dev/null || true)"
if [[ -n "${SUSPECT}" ]]; then
  echo "error: package contains paths that look like restricted extracts; aborting" >&2
  echo "${SUSPECT}" >&2
  exit 1
fi

FILE_COUNT="$(find "${STAGE}" -type f | wc -l | tr -d ' ')"
BYTE_COUNT="$(du -sb "${STAGE}" | awk '{print $1}')"

mkdir -p "${OUT_DIR}"
rm -f "${ZIP_PATH}" "${TAR_PATH}" "${MANIFEST}" "${SHAFILE}"

(
  cd "${OUT_DIR}/.stage"
  zip -qr "${ZIP_PATH}" "${NAME}-v${VERSION}"
  tar -czf "${TAR_PATH}" "${NAME}-v${VERSION}"
)

{
  echo "PhysioNet software package"
  echo "=========================="
  echo "name:        ${NAME}"
  echo "version:     ${VERSION}"
  echo "git_commit:  $(git rev-parse HEAD)"
  echo "git_branch:  ${BRANCH}"
  echo "built_utc:   $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "file_count:  ${FILE_COUNT}"
  echo "bytes:       ${BYTE_COUNT}"
  echo "zip:         $(basename "${ZIP_PATH}")"
  echo "tar_gz:      $(basename "${TAR_PATH}")"
  echo
  echo "Included top-level:"
  ls -1 "${STAGE}" | sed 's/^/  /'
  echo
  echo "Excluded intentionally (not in deposit):"
  echo "  - .venv / .venv2 / venv / node_modules / web/dist"
  echo "  - model weights (*.pkl), local PHI, data/uploads, data/processed contents"
  echo "  - ehr-risk-framework.zip and other self-zips"
  echo "  - research-paper/ and book/ (local academic drafts; gitignored)"
  echo "  - restricted MIMIC/PhysioNet extracts (users obtain separately under DUA)"
  echo
  echo "SHA-256:"
} > "${MANIFEST}"

(
  cd "${OUT_DIR}"
  sha256sum "$(basename "${ZIP_PATH}")" "$(basename "${TAR_PATH}")" | tee -a "$(basename "${MANIFEST}")" > "$(basename "${SHAFILE}")"
)

# Keep stage for local inspection; leave zip/tar/manifest as deliverables.
SIZE_ZIP="$(du -h "${ZIP_PATH}" | awk '{print $1}')"
SIZE_TAR="$(du -h "${TAR_PATH}" | awk '{print $1}')"

echo
echo "Package ready:"
echo "  ${ZIP_PATH}  (${SIZE_ZIP})"
echo "  ${TAR_PATH}  (${SIZE_TAR})"
echo "  ${MANIFEST}"
echo "  ${SHAFILE}"
echo
echo "Upload the .zip (or .tar.gz) on PhysioNet as the software content."
echo "Copy Title/Abstract from PHYSIONET.md or docs/physionet_submission.md."
