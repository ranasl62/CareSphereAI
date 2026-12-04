---
title: 'EHR Risk Framework: open software for leakage-aware risk prediction and model resilience'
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

EHR Risk Framework (v1.1.1) is research software for binary risk prediction on longitudinal tabular extracts from electronic health records (EHRs). The Python package is `openhealth`; the command-line interface is `ehr-ai`. Given an index time for each patient, the usual question is whether an outcome occurs within a later horizon (for example a chronic-disease or readmission window). In practice that question is easy to answer incorrectly: features may include events after the index, the same patient may appear in both training and test sets, and evaluation may stop at ranking metrics such as ROC-AUC [@kaufman2012leakage; @davis2023label; @goldstein2017opportunities].

The software treats the prediction-time contract as part of the default pipeline. Features are built only from data available at or before the index. Labels are taken from the open interval after the index through the horizon. Train and test partitions are patient-disjoint when patient-level claims are intended. A leakage-audit job counts post-index feature events and fails the run when that count is nonzero. Supported learners include logistic regression, random forest, and XGBoost, with optional isotonic calibration and reporting of Brier score and expected calibration error (ECE) alongside discrimination metrics [@niculescu2005predicting; @pedregosa2011scikit; @van2019calibration]. Optional SHAP and fairness jobs write artifacts next to the metrics [@lundberg2017unified]. A FastAPI backend, Angular front end, and Docker Compose stack provide a small research workbench for import, training, audit, cohort scoring, drift checks, a filesystem model registry with rollback, and trust packs. Related model-resilience jobs check artifact checksums against those packs, run simple tabular noise stress tests, and write an educational membership-gap probe. These jobs support research integrity work; they are not a cybersecurity product.

The package is intended for research and teaching. It is not a medical device, not software as a medical device (SaMD), and not for patient care. Public deposits contain no protected health information.

Repository: [https://github.com/ranasl62/ehr-risk-framework](https://github.com/ranasl62/ehr-risk-framework) (MIT).  
Documentation: [https://ehr.larucare.com/](https://ehr.larucare.com/).  
Demo: [https://ehr-risk-framework.larucare.com/](https://ehr-risk-framework.larucare.com/).  
Cite the version DOI: [@ehr_risk_framework2026]. Concept DOI: [10.5281/zenodo.21448693](https://doi.org/10.5281/zenodo.21448693).

# Statement of need

Horizon-based risk models on EHR extracts remain common, and so do temporal bookkeeping errors that inflate reported performance relative to what a prospective prediction-time setup can support [@goldstein2017opportunities; @kaufman2012leakage]. When the index is left implicit, later observations can enter feature tables, process codes can leak into labels, and calibration can be omitted even when decisions will use predicted probabilities [@davis2023label; @van2019calibration]. Attribution and fairness tooling is often added after a high ROC-AUC rather than as part of a reproducible run [@lundberg2017unified].

The intended users are graduate researchers who need a CSV-first pipeline they can defend before a data-use agreement; instructors who want students to see an audit fail when post-index features are present; and methods analysts who prefer task YAML, training manifests, named runs, and a modest UI instead of a single private notebook. Broader toolkits for sequences and deep clinical models still require a defined prediction time [@yang2023pyhealth; @wu2026pyhealth2]. This package addresses the narrower case of tabular, multi-horizon tasks with index truncation, a fail-closed audit, and calibration reported by default, and it documents that scope explicitly.

# State of the field

FIDDLE provides flexible windowed preprocessing for structured clinical data and has been used in ICU settings [@tang2020fiddle]. PyHealth and PyHealth 2.0 emphasize dataset loaders, deep models, and multimodal breadth [@yang2023pyhealth; @wu2026pyhealth2]. OHDSI PatientLevelPrediction is the standard path for observational prediction on an OMOP common data model [@reps2018plp]. Classical learning and explanation here rely on scikit-learn and SHAP [@pedregosa2011scikit; @niculescu2005predicting; @lundberg2017unified].

EHR Risk Framework was developed as a separate package because those projects solve related but different problems. FIDDLE focuses on feature construction rather than a training-time audit that fails closed when post-index feature events appear. PyHealth 2.0 is stronger on deep and multimodal workflows; it does not, by default, enforce index truncation and a post-index audit for CSV-first tabular horizon tasks. PatientLevelPrediction assumes an OMOP study setup that many teaching and early methods users do not have. The contribution of this work is a compact research workbench that keeps temporal integrity and calibration reporting in the default path. It is meant to complement those tools, not replace them.

# Software design

The main design choice is to treat temporal integrity as a default rather than an optional checklist. Rows after the index are dropped before feature aggregation. Labels are restricted to $(t_{\mathrm{index}}, t_{\mathrm{index}}+H]$. Patient identifiers do not cross the train and test cut when a patient-level claim is intended. The leakage-audit job shares the same interface as training and stops the run when post-index feature events are found.

Calibration is treated as part of evaluation. After optional isotonic regression, Brier score and ECE are reported with ROC-AUC and PR-AUC [@niculescu2005predicting; @van2019calibration]. SHAP and fairness jobs write files for inspection; they do not certify causal effects or equity outcomes [@lundberg2017unified]. Task definitions, training manifests, named runs, checksum-gated registry promotion, and Docker Compose packaging are there so a lab can repeat a run and inspect what was promoted. The workbench also supports cohort batch scoring, events-to-features scoring, and the model-resilience reports noted above.

Explicit non-goals include sequence and foundation-model architectures, full FHIR or OMOP servers (subset importers only), redistribution or scoring of credentialed corpora such as MIMIC in this paper, clinical decision support thresholds, and operational cybersecurity or cyber-resilience claims beyond the research model-integrity checks described here.

# Research impact statement

This submission describes software, not clinical performance. Documented use so far is by the author: regenerable synthetic checks of integrity, calibration, and artifact hashes in methods work; a public Zenodo archive with tagged GitHub releases as the citable artifact; and a methods book by the same author on EHR-based early detection and clinical risk prediction (ISBN 978-984-29284-1-3) that uses this stack as the implementation vehicle for teaching leakage-aware modeling and calibration. The book is instructional material. It is not evidence of independent laboratory adoption.

No third-party publications, named clinical deployments, or credentialed AUCs are claimed. Near-term significance rests on concrete readiness signals: automated tests and continuous integration, an MIT license, Docker packaging, documentation, a live research demo, and an explicit research-only scope. A longer unpublished tools manuscript exists for a later venue; it is not co-submitted here and does not introduce clinical results.

# AI usage disclosure

Cursor (Composer-family models, 2026) was used to help draft and edit this `paper.md` from repository documentation and an unpublished methods draft, and occasionally to assist with routine code and documentation maintenance elsewhere in the repository. It was not used to invent metrics, users, or credentialed evaluations. The author reviewed and revised all AI-assisted text and remains responsible for the content. Design decisions such as index and horizon truncation, the fail-closed audit, calibration reporting, and the research-only scope were made by the author. Conversational AI was not used for correspondence with editors or reviewers.

# Conflict of interest

The author declares no competing financial interests. The author is the sole maintainer of the software. JOSS does not charge an article processing charge. Support: support@larucare.com.

# Acknowledgements

No specific grant funded this work. EHR Risk Framework is independent academic research software and is not intended for clinical use.

# References
