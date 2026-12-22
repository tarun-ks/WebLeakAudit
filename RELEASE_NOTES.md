# Release notes

## 0.1.0-beta

First public version. Scope: one model family, one benchmark (WebMainBench).

**Included**
- Audit, strip and marker-only F1 scripts, standard library plus lxml (`scripts/`).
- Per-page scores for four systems on 545 pages and for 42 models (three replicates, four contamination shares, four wrapper encodings, plus a pipeline control) (`results/`, checksums in `SHA256SUMS`). Page and host identifiers are pseudonymous.
- `docs/EXPERIMENTAL_PROTOCOL.md`, `docs/TRAIN_EVAL_OVERLAP.md` (520 identical pages, 25 remaining) and a licence review of the data sources (`docs/DATA_PROVENANCE.md`).
- `scripts/verify_headline.py`: recomputes the headline numbers and the dose-response cells from those tables and exits non-zero on any mismatch.
- `scripts/make_figures.py`: redraws both figures from the tables.
- Unit tests, a synthetic six-page demo, and a CI workflow.

**Verified before release (author's machine, macOS arm64, Python 3.15.2)**
- Tests and headline check pass from a fresh clone in a new virtual environment that holds only numpy 2.5.5 and lxml 6.2.1.
- `strip_markers.py --check-all` leaves visible text identical on all 545 pages of the local WebMainBench-545 copy.
- `marker_only_f1.py` gives 0.9621 on that copy.

**CI**: the workflow runs tests, headline verification, demo and figure redraw on Python 3.12 to 3.15 (Ubuntu x86_64). The Actions tab shows the current status.

**Not verified**
- Windows, and macOS beyond the author's machine.
- Python versions outside 3.12 to 3.15.
- Retraining. The 42 models cannot be rebuilt from this repository (`docs/REPRODUCE_FROM_SCRATCH.md`).
- Any effect of the markers on the official evaluator or on published scores.

**Known limits**: one model family; synthetic wrapped pages with one wrapping rule; the size of the contamination effect varies a lot across the three replicates; the translation-plugin markup is not removed by the cleaning.
