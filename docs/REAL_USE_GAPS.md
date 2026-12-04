# Real-use gaps — EHR Risk Framework

**Goal:** Move from “research/education demo that runs on teaching CSVs” toward a workbench labs can use on **their own** EHR extracts (still **not** a regulated clinical device).

**Analysis date:** 2026-12-02  
**Scope:** Code + ops + data contracts in this repo. Clinical validation / FDA claims are out of scope (see `LIMITATIONS.md`).

---

## How to read this list

| Priority | Meaning |
|----------|---------|
| **P0** | Breaks trust or destroys data today — fix before any “real” BYO use |
| **P1** | Blocks common real workflows (import, SQL, monitor, batch) |
| **P2** | Needed for serious lab deployment / governance |
| **P3** | Nice-to-have / deferred (see also `GAP_CLOSURES.md`) |

Status: `OPEN` · `IN_PROGRESS` · `DONE` · `CLOSED` (out of scope / wontfix with mitigation)

---

## P0 — Critical bugs

| ID | Gap | Evidence | Status |
|----|-----|----------|--------|
| **G1** | **Dataset delete follows symlink and deletes teaching CSV** | `data/raw/ehr_data.csv` → `data/demo/ehr_data.csv`. `delete_dataset_file` unlinks the symlink then `target.unlink()` on the real demo file. Issue [#13](https://github.com/ranasl62/ehr-risk-framework/issues/13). | DONE |
| **G2** | **SQL import fails without SQLAlchemy on default install** | `import_sql` ImportError → ValueError. `sqlalchemy` only in `[sql]` extra; `requirements.txt` historically omitted it. Issue [#17](https://github.com/ranasl62/ehr-risk-framework/issues/17). | DONE |
| **G3** | **CI / coverage gap on SQL happy path** | ImportError path tested; connect/`read_sql` lines under-covered; `cov-fail-under=100` fails if suite incomplete. Issue [#16](https://github.com/ranasl62/ehr-risk-framework/issues/16). | DONE |

---

## P1 — Real workflow blockers

| ID | Gap | Why it matters for real use | Status |
|----|-----|-----------------------------|--------|
| **G4** | **No cohort / batch predict** | `POST /v1/predict` is single-row (or small). Real research needs CSV-in → scored CSV-out with schema check. | DONE |
| **G5** | **Drift / PSI not wired as a first-class job** | `monitoring/psi.py` exists; no `/v1/jobs/drift` or Results UI loop comparing train vs new scores. | DONE |
| **G6** | **Predict from longitudinal events missing** | Real EHR feeds events, not pre-built `w30d_*` columns. Need “events → feature build → score” path for BYO. | DONE |
| **G7** | **FHIR/OMOP adapters are thin** | Subset importers only; weak validation; easy to silently drop fields. Real hospital extracts need clearer errors + fixtures. | DONE |
| **G8** | **Upload size ~50MB hard stop** | Real longitudinal extracts exceed this; no chunked upload / server-side path for large files. | DONE |
| **G9** | **Teaching fixtures unprotected** | Even after G1, UI can delete `data/demo/*.csv` directly. Bundled demos should be read-only. | DONE |

---

## P2 — Lab deployment / governance

| ID | Gap | Why it matters | Status |
|----|-----|----------------|--------|
| **G10** | **Auth is optional API_KEY only** | Fine for laptop; not enough for shared lab server (roles, audit who imported PHI-adjacent data). | DONE |
| **G11** | **Weak audit trail for data ops** | `events.jsonl` exists but delete/import/promote are not a reviewable compliance log. | DONE |
| **G12** | **Single heavy job at a time** | No queue isolation; one train blocks others — painful for shared use. | DONE |
| **G13** | **Model registry is filesystem-only** | Promote to `model.pkl`; limited rollback, no signed artifacts / checksum gate beyond run manifests. | DONE |
| **G14** | **Fairness optional / easy to skip** | Real use needs default group-column prompts + hard fail option when groups missing. | DONE |
| **G15** | **External validation is manual CSV only** | No multi-site protocol helper (site_id, frozen schema hash, report template). | DONE |

---

## P3 — Out of scope (CLOSED — intentional)

These are **not** incomplete work. They stay out of product scope; each has an accepted mitigation.

| ID | Gap | Status | Accepted mitigation |
|----|-----|--------|---------------------|
| **G16** | LSTM / Transformers | CLOSED | Listed under unsupported models; Train/Config refuse LSTM |
| **G17** | Full AutoML / Optuna | CLOSED | Light HPO grid (`POST /v1/jobs/hpo`) only |
| **G18** | Multi-tenant SaaS | CLOSED | Operator `API_KEY` + viewer `API_KEY_READONLY`; `EHR_REQUIRE_API_KEY` |
| **G19** | Clinical decision thresholds as CDS | CLOSED | Research operating points (`/v1/reports/thresholds`) — not CDS |
| **G20** | Hard-kill of running sklearn fits | CLOSED | Best-effort cancel (queued hard-cancel; running flagged) |

---

## What “real use” means here (honest)

**In scope:** A researcher loads **their** de-identified or IRB-approved extract, maps columns, trains with leakage-safe splits, audits, calibrates, explains, exports a trust pack, scores a hold-out cohort.

**Out of scope:** Bedside CDS, EHR write-back, PHI on the public demo host, FDA/CE claims.

---

## Work order (this pass)

1. **G1 + G9** — Fix symlink delete; protect bundled demo files; tests — DONE  
2. **G2 + G3** — Declare SQLAlchemy in default deps; success-path test; coverage — DONE  
3. **G4** — Batch predict (CSV) + tests — DONE  
4. **G5** — Drift job wrapping PSI + tests — DONE  
5. **G6–G8, G11, G14** — Events score path, adapter validation, large from-path, data-ops audit, fairness `require_groups` — DONE  
6. **G10** — Operator + read-only API keys + `EHR_REQUIRE_API_KEY` — DONE  
7. **G12** — Job queue (`JOB_MAX_WORKERS` / `JOB_QUEUE_LIMIT`; heavy kinds serialize) — DONE  
8. **G13** — Registry checksum gate + backup + `POST /v1/registry/rollback` — DONE  
9. **G15** — Multi-site external validation (`/v1/jobs/external-validate-multi`) — DONE  
10. **G16–G20** — CLOSED as out-of-scope with mitigations  
11. **UI wiring** — Datasets server-path, Results drift/registry/multi-site/audit, Predict cohort scoring — DONE  

**Gap list complete:** G1–G15 = DONE · G16–G20 = CLOSED (wontfix / out of scope).

Docs updated: `RESEARCH_WORKFLOW.md`, `external_validation.md`, `researcher_quickstart.md`, `SECURITY.md`, `threat_model.md`, `limits/`, `api/`, `.env.example`, `README.md`.  
E2E: `tests/test_e2e_features.py::test_e2e_real_use_gaps_paths` · Playwright `web/e2e/smoke.spec.ts` real-use UI smoke.

Progress is tracked by updating the **Status** column in this file.
