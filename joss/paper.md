---
title: 'EHR Risk Framework: A Leakage-Aware, Calibrated, and Explainable Open Framework for EHR-Based Risk Prediction'
tags:
  - Python
  - electronic health records
  - risk prediction
  - temporal leakage
  - calibration
  - explainable AI
  - research software
  - health informatics
authors:
  - given-names: Md Rana
    surname: Hossain
    orcid: 0009-0005-5996-719X
    corresponding: true
    affiliation: 1
affiliations:
  - name: Maharishi International University, Fairfield, Iowa, United States
    index: 1
    ror: 00qv5rb32
date: 4 December 2026
bibliography: paper.bib
---

# Summary

EHR Risk Framework (v1.1.1; Python package `openhealth`, CLI `ehr-ai`) is open research software for **horizon-based binary risk models** on longitudinal, tabular electronic health record (EHR) extracts. At a defined index time, the task is whether an outcome occurs within a later window (for example chronic-disease or readmission-style horizons). Notebooks often answer that incorrectly: post-index events enter features, patients cross the train/test cut, and only ranking metrics are reported [@kaufman2012leakage; @davis2023label; @goldstein2017opportunities].

The software hardens a small contract. Features are truncated at index time; labels come only from the post-index horizon; splits are patient-disjoint; a leakage audit fails closed when post-index feature events appear. Training covers logistic regression, random forest, and XGBoost with optional isotonic calibration and routine Brier score and expected calibration error (ECE) [@niculescu2005predicting; @pedregosa2011scikit; @van2019calibration]. SHAP and exploratory fairness jobs write artifacts beside the metrics [@lundberg2017unified]. A FastAPI + Angular + Docker workbench supports teaching and early methods work, including cohort batch scoring, events-to-features scoring, drift checks, a filesystem registry with rollback, multi-site validation helpers, trust/resilience packs, and optional operator/viewer API keys.

The software is a **research and education prototype**—not a medical device, not SaMD, and not for patient care. Public deposits contain no protected health information.

Code: [https://github.com/ranasl62/ehr-risk-framework](https://github.com/ranasl62/ehr-risk-framework) (MIT).  
Docs: [https://ehr.larucare.com/](https://ehr.larucare.com/). Demo: [https://ehr-risk-framework.larucare.com/](https://ehr-risk-framework.larucare.com/).  
Archive (cite **version** DOI): [@ehr_risk_framework2026]. Concept DOI: [10.5281/zenodo.21448693](https://doi.org/10.5281/zenodo.21448693).

# Statement of need

Horizon-based EHR risk studies remain common, and so do bookkeeping failures that inflate metrics beyond what a prospective prediction-time contract can support [@goldstein2017opportunities; @kaufman2012leakage]. When the index is implicit, features can include later observations, labels can leak through process codes, and calibration is skipped even when probabilities will be thresholded [@davis2023label; @van2019calibration]. Explanation and fairness libraries exist but are often bolted on after an attractive ROC-AUC [@lundberg2017unified].

EHR Risk Framework targets three audiences: (1) graduate researchers who need a defensible CSV-first pipeline before a data-use agreement; (2) instructors who want students to *see* a leakage audit fail; (3) methods analysts who need task YAML, manifests, named runs, and a small research UI outside one private notebook. The need is not another model zoo but an **open fail-closed workbench**: index/horizon truncation by default, calibration as a first-class output, and trust jobs that leave files. Sequence and foundation-model toolkits still require a defined prediction time [@yang2023pyhealth; @wu2026pyhealth2]; this package addresses the narrower tabular multi-window case and documents that limit.

# State of the field

**FIDDLE** builds reusable windowed features and reports ICU results [@tang2020fiddle]. **PyHealth** / **PyHealth 2.0** emphasize dataset loaders, deep models, and multimodal breadth [@yang2023pyhealth; @wu2026pyhealth2]. **OHDSI PatientLevelPrediction** is the OMOP-native observational prediction path [@reps2018plp]. Scikit-learn and SHAP supply the classical learners, isotonic calibration, and local attributions used here [@pedregosa2011scikit; @niculescu2005predicting; @lundberg2017unified].

This package is not a thin wrapper on those projects. FIDDLE is feature construction, not a training-time fail-closed audit plus Docker research loop. PyHealth 2.0 competes on breadth; it does not, by default, enforce index truncation and a post-index audit for CSV-first tabular horizon tasks. OHDSI PLP assumes an OMOP CDM study many teaching users do not have. EHR Risk Framework occupies the gap where a compact workbench should refuse to skip temporal integrity and calibration reporting—complementary to, not a replacement for, those tools.

# Software design

**Integrity defaults beat optional helper scripts.** Rows after index are dropped before aggregation. Labels are restricted to $(t_{\mathrm{index}}, t_{\mathrm{index}}+H]$. Patient IDs do not cross the train/test cut when a patient-level claim is intended. The leakage-audit job counts post-index feature events and fails the run when that count is nonzero—in the same API as training.

Calibration is part of evaluation: after optional isotonic regression, Brier and ECE sit next to ROC-AUC and PR-AUC [@niculescu2005predicting; @van2019calibration]. SHAP and fairness jobs write artifacts; they do not certify causality or equity [@lundberg2017unified]. Task YAML, training manifests, named runs, trust packs, and a checksum-gated registry keep promotion inspectable. Docker Compose starts FastAPI and Angular so a lab can import a demo or bring-your-own CSV, train, audit, score a cohort, and inspect calibration without a private stack.

**Non-goals (intentional):** LSTM/Transformers/multimodal foundation models; full FHIR/OMOP servers (subset importers only); redistributing or scoring credentialed corpora such as MIMIC in this paper; clinical decision thresholds as CDS.

# Research impact statement

This submission reports **software**, not clinical performance. Realized research use by the author includes: (1) regenerable synthetic verification of integrity, calibration, and artifact hashes used in the author’s methods work; (2) a public Zenodo archive and tagged GitHub releases used as the citable software artifact; (3) a methods book by the same author on EHR-based early detection and clinical risk prediction (ISBN 978-984-29284-1-3) that teaches leakage-aware modeling and calibration with this stack as the implementation vehicle. That book is teaching material, not evidence of independent laboratory adoption.

No third-party published analyses, named clinical users, or credentialed AUCs are claimed. Near-term significance is community-readiness: CI and tests, MIT license, Docker packaging, documentation, a live research demo, and an explicit research-only scope. A longer unpublished tools manuscript exists locally for a later venue; it is not co-submitted here and invents no clinical results.

# AI usage disclosure

Generative AI assisted this submission as follows:

- **Tools:** Cursor IDE agent (Composer family models, 2026) for drafting and copy-editing of this JOSS `paper.md` from existing repository documentation and a longer unpublished methods draft; occasional code/docs assistance elsewhere in the repository during maintenance.
- **Scope:** prose drafting, restructuring, and wording polish for the paper; not invention of empirical metrics, users, or credentialed evaluations.
- **Human review:** The author reviewed, edited, and validated all AI-assisted text and asserts responsibility for accuracy, originality, licensing, and ethics. Core design decisions—index/horizon truncation, fail-closed audit, calibration-first evaluation, and research-only scope—were made by the author.

Conversational AI was not used to mediate author–editor or author–reviewer exchanges.

# Conflict of interest

The author declares no competing financial interests. The author is the sole maintainer of the software and receives no publication APC funding for this submission (JOSS charges none). Support contact: support@larucare.com.

# Acknowledgements

No specific grant funded this work. The EHR Risk Framework is independent academic research software and is not intended for clinical deployment.

# References
