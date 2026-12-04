# JOSS paper — EHR Risk Framework

Short software paper for the [Journal of Open Source Software](https://joss.theoj.org/). APC is free. Software is the contribution.

- Manuscript: [`paper.md`](paper.md) (refreshed 2026-12-04 for v1.1.1 / real-use workbench surfaces)
- Bibliography: [`paper.bib`](paper.bib) (all in-text cites resolve)
- Preview PDF: [`paper.pdf`](paper.pdf) (Pandoc `--citeproc`; regenerate below)
- Venue decision: [`../paper/PUBLISHING.md`](../paper/PUBLISHING.md)

## Cite the archive (one DOI)

Use version DOI **10.5281/zenodo.21499392** (latest archived record).  
Concept DOI **10.5281/zenodo.21448693** is the parent of all versions — note it, do not double-cite as a second product.

## Scope

Research and education prototype. Not a medical device. No SaMD, no clinical AUCs, no invented users.

**Length note:** This JOSS note is intentionally short. For the **≥20-page / ≥30-reference** tools manuscript, use [`../paper/full-manuscript.pdf`](../paper/full-manuscript.pdf) (source: `research-paper/`).

## Completion status (in-repo)

| Item | Status |
|------|--------|
| JOSS short manuscript (`paper.md`) | Done — submission-ready text |
| Bibliography hygiene | Done |
| Citeable PDF (`paper.pdf`) | Done (Pandoc); optional Inara rebuild |
| Zenodo version DOI in text + bib | Done |
| Honest research-only / non-goals language | Done |
| arXiv upload of this short PDF | **Human** — do in parallel anytime |
| JOSS portal submit | **Human** — wait until ≥6 months public history (~**2026-09-29**+) |
| Long BMC-style draft (`research-paper/`) | Deferred — do **not** submit first |

## Preview PDF

From this directory:

```bash
pandoc paper.md -o paper.pdf --citeproc --bibliography=paper.bib -V geometry:margin=1in
```

Optional JOSS-shaped build with [Inara](https://github.com/openjournals/inara):

```bash
docker run --rm -v "$PWD":/data openjournals/inara:latest
```

## Submit (human checklist)

1. Wait until the GitHub repo has **>6 months** of public history (first commits 2026-03-29 → submit after **~29 September 2026**).
2. (Recommended) Post [`paper.pdf`](paper.pdf) to arXiv (`cs.LG` or `cs.SE`) for a dated public cite; JOSS allows preprints.
3. Open [JOSS new paper](https://joss.theoj.org/papers/new).
4. Point the paper path at `joss/paper.md` on `https://github.com/ranasl62/ehr-risk-framework`.
5. Do **not** submit the long `research-paper/manuscript.md` to BMC MIDM as the first shot.
