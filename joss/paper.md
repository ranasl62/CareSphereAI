---
title: 'EHR Risk Framework: A Leakage-Aware, Calibrated, and Explainable Open Framework for EHR-Based Chronic Disease Risk Prediction'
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

EHR Risk Framework (v1.1.1) is open research software for building and checking **horizon-based binary risk models** from longitudinal, tabular electronic health record (EHR) extracts. A typical task asks, at a defined index time, whether an outcome occurs within a later window (for example a chronic-disease or readmission-style horizon). In ad-hoc notebooks that question is easy to answer incorrectly: post-index events enter features, the same patient appears in train and test, and only ranking metrics are reported [@kaufman2012leakage; @davis2023label; @goldstein2017opportunities].

The software makes a small contract hard to skip. Features are truncated at index time; labels are taken only from the post-index horizon; splits are patient-disjoint; a leakage audit fails closed when post-index feature events appear. Training covers logistic regression, random forest, and XGBoost, with optional isotonic calibration and routine Brier score and expected calibration error (ECE) [@niculescu2005predicting; @pedregosa2011scikit; @van2019calibration]. SHAP attributions and exploratory fairness summaries are ordinary jobs that write artifacts, not optional afterthoughts [@lundberg2017unified]. A FastAPI service, Angular workbench, task YAML, and Docker Compose loop support teaching and early methods work. Beyond single-row demos, the workbench also supports cohort batch scoring, scoring from longitudinal events, drift (PSI) checks, a filesystem model registry with rollback, multi-site external-validation helpers, resilience/trust-pack artifacts, and optional operator/viewer API keys for shared lab hosts.

The intended users are health-informatics researchers, instructors, and methods analysts who need a fail-closed tabular workbench before they touch credentialed extracts. The software is a **research and education prototype**. It is not a medical device, not Software as a Medical Device (SaMD), and not for patient care. Public deposits contain no protected health information.

Code: [https://github.com/ranasl62/ehr-risk-framework](https://github.com/ranasl62/ehr-risk-framework).  
Documentation: [https://ehr.larucare.com/](https://ehr.larucare.com/).  
Live research demo: [https://ehr-risk-framework.larucare.com/](https://ehr-risk-framework.larucare.com/).  
Archived software (cite the **version** DOI): [@ehr_risk_framework2026]. The Zenodo **concept** DOI (parent of all versions) is [10.5281/zenodo.21448693](https://doi.org/10.5281/zenodo.21448693).

# Statement of need

Horizon-based EHR risk studies remain common, and so do the bookkeeping failures that make their metrics look stronger than the prediction-time contract can support [@goldstein2017opportunities; @kaufman2012leakage]. When the index event is left implicit, it is straightforward to compute features on later observations, to leak labels through contemporaneous process codes, and to skip calibration even when probabilities will be thresholded [@davis2023label; @van2019calibration]. Libraries for explanation and fairness exist, but they are often wired in after a notebook already reports an attractive ROC-AUC [@lundberg2017unified].

EHR Risk Framework is built for three groups:

1. Graduate researchers who want a defensible CSV-first pipeline before working under a data-use agreement.
2. Instructors who need students to *see* a leakage audit fail, rather than only reading that leakage is possible.
3. Methods analysts who want task configuration, training manifests, named runs, and a small research interface that does not live in one private notebook.

The need is therefore not another model zoo. The need is an **open fail-closed workbench**: index/horizon truncation by default, calibration statistics as first-class outputs, and trust jobs that leave files beside the metrics table. Sequence models and foundation-model benchmarks still require a defined prediction time [@yang2023pyhealth; @wu2026pyhealth2]; this package addresses the narrower tabular multi-window case and documents that limit in the repository.

# State of the field

Several mature tools overlap parts of this problem. **FIDDLE** constructs reusable windowed features from structured clinical data and reports results on public ICU corpora [@tang2020fiddle]. **PyHealth** and **PyHealth 2.0** provide broad dataset loaders, predictive tasks, and clinical deep-learning modules, including interpretability and uncertainty components [@yang2023pyhealth; @wu2026pyhealth2]. **OHDSI PatientLevelPrediction** is the standard path for OMOP-native observational prediction studies [@reps2018plp]. Scikit-learn supplies the classical learners and isotonic calibration used here [@pedregosa2011scikit; @niculescu2005predicting]. SHAP supplies local attributions for those model classes [@lundberg2017unified].

This package was written rather than extended as a thin wrapper on those projects because the design target is different. FIDDLE is a feature-construction pipeline, not a training-time fail-closed leakage audit plus Docker research loop. PyHealth 2.0 competes on model, dataset, and modality breadth; it does not, by default, enforce index-time truncation and a post-index audit for CSV-first tabular horizon tasks. OHDSI PLP assumes an OMOP CDM study that many teaching and early-methods users do not have. EHR Risk Framework does not replace those tools. It occupies the gap where a compact workbench should refuse to skip temporal integrity and calibration reporting.

# Software design

The architectural bet is that **integrity defaults beat optional helper scripts**. Feature rows with timestamps after index are dropped before aggregation. Labels are restricted to $(t_{\mathrm{index}}, t_{\mathrm{index}}+H]$. Patient identifiers never cross the train/test cut when a patient-level claim is intended. A leakage-audit job counts post-index feature events and fails the run when that count is nonzero. Those checks are jobs in the same API as training, not a separate checklist the user might ignore.

Calibration is treated as part of evaluation, not as a figure for the appendix. After optional isotonic regression, the software writes Brier score and ECE next to ROC-AUC and PR-AUC [@niculescu2005predicting; @van2019calibration]. SHAP and exploratory fairness jobs write artifacts for the fitted model; they are not certifications of causality or equity [@lundberg2017unified].

Packaging follows a researcher loop rather than a library-only API. Task YAML describes the outcome, horizon, and windows. Training manifests record data hashes and index policy. Named runs, trust packs, and a filesystem model registry (checksum gate and one-step rollback) keep promotion inspectable. Docker Compose starts FastAPI and the Angular workbench so a lab or course can import a demo or bring-your-own CSV, train, audit, score a cohort, and inspect calibration without assembling a private stack. Optional API keys distinguish operator and read-only viewer roles on shared hosts. The Python package name is `openhealth`; the CLI is `ehr-ai`.

What we refused also matters. LSTM, Transformer, and multimodal foundation models are explicit non-goals. FHIR/OMOP adapters are subset importers, not full servers. Default demos are synthetic or teaching CSVs. Credentialed corpora such as MIMIC are never redistributed and are not scored in this paper.

# Features

- Index/horizon feature construction with fail-closed leakage audit and patient-disjoint splits.
- Logistic regression, random forest, and XGBoost, with optional isotonic calibration and Brier/ECE reporting.
- SHAP explanations and exploratory fairness summaries as durable run artifacts.
- Task YAML, named experiment runs, SHA-256 manifests, trust packs, and registry promote/rollback.
- Cohort batch scoring and events-to-features scoring paths for bring-your-own extracts.
- Drift (population stability) jobs, multi-site external-validation helpers, and research-only resilience checks.
- FastAPI + Angular research workbench, Docker images, optional lab API-key roles, public documentation, and a hosted research demo.
- MIT license; model card and limitations documents that state non-goals.

# Research impact statement

This submission reports **software**, not clinical performance. The author uses the framework as the implementation vehicle for leakage-aware, calibrated, explainable EHR risk methods: regenerable synthetic verification (integrity audit, calibration jobs, artifact hashes), public documentation, a live research demo, and a versioned Zenodo archive. A methods book by the same author on EHR-based early detection and clinical risk prediction (ISBN 978-984-29284-1-3) covers leakage-aware modeling and calibration as teaching material. That book is not evidence of independent laboratory adoption of this repository.

No third-party published analyses, named clinical users, or credentialed AUCs are claimed here. GitHub visibility, documentation traffic, and demo uptime are early research-software signals only. The near-term significance of the package is community-readiness: tests and CI, tagged releases, an OSI-approved license, Docker packaging, and an explicit research-only scope. Independent reuse, if it occurs, should be documented later with dated citations rather than asserted now.

# AI usage disclosure

Generative writing tools assisted with drafting and copy-editing this JOSS paper from existing repository documentation and a longer unpublished methods manuscript. The author reviewed, edited, and takes responsibility for every claim, citation, and limitation statement. Core design decisions—index/horizon truncation, fail-closed audit, calibration-first evaluation, and the research-only scope—were made by the author. No generative tool was used to invent empirical results, users, or credentialed evaluations.

# Acknowledgements

No specific grant funded this work. The EHR Risk Framework is independent academic research software. It is not a Volkswagen product and is not intended for clinical deployment.

# References
