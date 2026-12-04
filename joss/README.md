# JOSS paper — EHR Risk Framework

Short software paper for the [Journal of Open Source Software](https://joss.theoj.org/). APC is free. Software is the contribution.

- Manuscript: [`paper.md`](paper.md)
- Bibliography: [`paper.bib`](paper.bib)
- Venue decision: [`../paper/PUBLISHING.md`](../paper/PUBLISHING.md)

## Cite the archive (one DOI)

Use version DOI **10.5281/zenodo.21499392** (latest archived record).  
Concept DOI **10.5281/zenodo.21448693** is the parent of all versions — note it, do not double-cite as a second product.

## Scope

Research and education prototype. Not a medical device. No SaMD, no clinical AUCs, no invented users.

## Preview PDF (optional)

From this directory, with [Inara](https://github.com/openjournals/inara):

```bash
docker run --rm -v "$PWD":/data openjournals/inara:latest
```

Or Pandoc:

```bash
pandoc paper.md -o paper.pdf --citeproc --bibliography=paper.bib
```

## Submit

1. Wait until the GitHub repo has **>6 months** of public history (first commits 2026-03-29 → submit after **~29 September 2026**).
2. Open [JOSS new paper](https://joss.theoj.org/papers/new).
3. Point the paper path at `joss/paper.md` on `https://github.com/ranasl62/ehr-risk-framework`.
4. In parallel, post the same short manuscript to arXiv for a dated cite.
