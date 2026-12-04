---
title: 'EHR Risk Framework: Open Software for Leakage-Aware Risk Prediction and Model Resilience'
tags:
  - Python
  - electronic health records
  - risk prediction
  - temporal leakage
  - calibration
  - explainable AI
  - model resilience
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

EHR Risk Framework (v1.2.0) is open research software for binary risk prediction on longitudinal tabular extracts from electronic health records (EHRs). The Python package is named `openhealth`; the command-line entry point is `ehr-ai`. In a typical task, each patient has an index time, and the label asks whether an outcome occurs within a later horizon (for example a chronic-disease or readmission window). That setup is easy to get wrong in ad hoc notebooks: post-index events can enter feature tables, the same patient can appear in both training and test sets, and evaluation may report only ranking metrics such as ROC-AUC [@kaufman2012leakage; @davis2023label; @goldstein2017opportunities].

The software keeps a prediction-time contract in the default path. Features use only information available at or before the index. Labels come from the post-index horizon. Train and test partitions are patient-disjoint when patient-level claims are intended. A leakage-audit job counts post-index feature events and fails the run when that count is nonzero. Learners include logistic regression, random forest, and XGBoost, with optional isotonic calibration and reporting of Brier score and expected calibration error (ECE) next to discrimination metrics [@niculescu2005predicting; @pedregosa2011scikit; @van2019calibration]. Optional SHAP and fairness jobs write artifacts beside those metrics [@lundberg2017unified]. A FastAPI backend, Angular front end, and Docker Compose stack provide a small research workbench for data import, training, audit, cohort scoring, drift checks, a filesystem model registry with rollback, and trust packs. Model-resilience jobs verify artifact checksums against trust packs, run simple tabular noise stress tests, and record an educational membership-gap probe for research integrity work.

The package is for research and teaching. It is not a medical device, not software as a medical device (SaMD), and not for patient care. Public deposits contain no protected health information.

Repository: [https://github.com/ranasl62/ehr-risk-framework](https://github.com/ranasl62/ehr-risk-framework) (MIT).  
Documentation: [https://ehr.larucare.com/](https://ehr.larucare.com/).  
Demo: [https://ehr-risk-framework.larucare.com/](https://ehr-risk-framework.larucare.com/).  
Cite the version DOI: [@ehr_risk_framework2026]. Concept DOI: [10.5281/zenodo.21448693](https://doi.org/10.5281/zenodo.21448693).

# Statement of need

Horizon-based risk models on EHR extracts remain common, and temporal bookkeeping errors remain a practical failure mode [@goldstein2017opportunities; @kaufman2012leakage]. When the index is left implicit, later observations can enter feature tables, process codes can leak into labels, and calibration can be skipped even when predicted probabilities will be thresholded [@davis2023label; @van2019calibration]. Attribution and fairness libraries are often applied after a strong ROC-AUC rather than as part of a reproducible training run [@lundberg2017unified].

The intended audience includes graduate researchers who need a CSV-first pipeline they can defend before a data-use agreement; instructors who want students to observe a failed audit when post-index features are present; and methods analysts who prefer task YAML, training manifests, named runs, and a modest user interface over a single private notebook. Broader toolkits for sequences and deep clinical models still require a defined prediction time [@yang2023pyhealth; @wu2026pyhealth2]. This package targets the narrower tabular, multi-horizon setting: index truncation by default, a fail-closed leakage audit, calibration reported with the usual discrimination metrics, and light model-resilience checks that leave inspectable files.

# State of the field

FIDDLE provides flexible windowed preprocessing for structured clinical data and has been applied in ICU settings [@tang2020fiddle]. PyHealth and PyHealth 2.0 emphasize dataset loaders, deep models, and multimodal breadth [@yang2023pyhealth; @wu2026pyhealth2]. OHDSI PatientLevelPrediction is the standard observational prediction path on an OMOP common data model [@reps2018plp]. Classical learning and local explanation in this package rely on scikit-learn and SHAP [@pedregosa2011scikit; @niculescu2005predicting; @lundberg2017unified].

EHR Risk Framework was built as a separate package because those projects address related but different needs. FIDDLE focuses on feature construction rather than a training-time audit that fails closed when post-index feature events appear. PyHealth 2.0 is stronger for deep and multimodal workflows; it does not, by default, enforce index truncation and a post-index audit for CSV-first tabular horizon tasks. PatientLevelPrediction assumes an OMOP study setup that many teaching and early methods users do not have. The contribution here is a compact research workbench that keeps temporal integrity and calibration reporting in the default path, with optional trust-pack and model-resilience artifacts. It is meant to complement those tools, not replace them.

# Software design

The central design choice is to treat temporal integrity as a default rather than an optional checklist. Rows after the index are dropped before feature aggregation. Labels are restricted to $(t_{\mathrm{index}}, t_{\mathrm{index}}+H]$. Patient identifiers do not cross the train and test cut when a patient-level claim is intended. The leakage-audit job uses the same interface surface as training and stops the run when post-index feature events are found.

Calibration is part of evaluation, not an afterthought. After optional isotonic regression, Brier score and ECE are reported with ROC-AUC and PR-AUC [@niculescu2005predicting; @van2019calibration]. SHAP and fairness jobs write files for inspection; they do not certify causal effects or equity outcomes [@lundberg2017unified]. Task definitions, training manifests, named runs, checksum-gated registry promotion, and Docker Compose packaging make a run inspectable after the fact. Cohort batch scoring and events-to-features scoring support early methods work. Trust packs and model-resilience reports cover artifact hash checks, simple noise stress tests, and an educational membership-gap probe; they are research integrity helpers, not an operational cybersecurity product.

Explicit non-goals include sequence and foundation-model architectures, full FHIR or OMOP servers (subset importers only), redistribution or scoring of credentialed corpora such as MIMIC in this paper, and clinical decision support thresholds.

# Research impact statement

This submission describes software, not clinical performance. Use documented to date is by the author: regenerable synthetic checks of integrity, calibration, and artifact hashes in methods work; a public Zenodo archive with tagged GitHub releases as the citable artifact; and a methods book by the same author on EHR-based early detection and clinical risk prediction (ISBN 978-984-29284-1-3) that uses this stack when teaching leakage-aware modeling and calibration. The book is instructional material, not evidence of independent laboratory adoption.

No third-party publications, named clinical deployments, or credentialed AUCs are claimed. Near-term significance is the public readiness of the artifact itself: automated tests and continuous integration, an MIT license, Docker packaging, documentation, a live research demo, and an explicit research-only scope. A longer unpublished tools manuscript exists for a later venue; it is not co-submitted here and does not introduce clinical results.

# AI usage disclosure

Generative AI (Cursor, Composer-family models, 2026) assisted with drafting and editing this paper from repository documentation and an unpublished methods draft, and with occasional routine code and documentation maintenance in the repository. It was not used to invent metrics, users, or credentialed evaluations. The author reviewed and revised all AI-assisted text and accepts responsibility for accuracy and originality. Core design choices—index and horizon truncation, the fail-closed audit, calibration reporting, and the research-only scope—were made by the author. Conversational AI was not used for correspondence with editors or reviewers.

# Conflict of interest

The author declares no competing financial interests and is the sole maintainer of the software. Support: support@larucare.com.

# Acknowledgements

No specific grant funded this work. EHR Risk Framework is independent academic research software and is not intended for clinical use.

# References
