# Release notes

## 0.2.0b1 (beta, on branch `v0.2-dev`, not yet merged or tagged)

WebLeakAudit becomes a tool you can point at your own dataset. This is the last planned feature release. After it, development is frozen and the repository takes user-reported issues only.

**New**
- `webleakaudit scan`: finds documented annotation artifacts and plugin residue. No reference text needed. Exit status 1 when artifacts are found (`--fail-on never` to turn that off).
- `webleakaudit discover`: scores tags, attributes, class tokens and short attribute values by how well they recover the reference text. Sorts them into known artifacts, review candidates and ordinary content. A feature is a review candidate only if it covers at least half of the pages, beats the whole page by at least 0.15 F1, appears on at least five hosts, and holds on hosts held out from selection. High F1 alone is never called leakage.
- `webleakaudit clean`: removes documented removable artifacts into a new file. With `--verify-text` it writes nothing unless the visible text of every changed page was parsed and is identical.
- Self-contained HTML report (`--report`), JSON output (`--json`), a Python API, and `pyproject.toml` (`pip install .`, Python 3.12 or later, one dependency: `lxml`).
- README rewritten around a quick start. The research findings moved to `docs/RESEARCH_FINDINGS.md`. Nothing in them changed.
- New documents: `docs/HOW_IT_WORKS.md`, `docs/VALIDATION_V0_2.md`, a sample report.

**Safety**
- Every output file (`clean --output`, `--json`, `--report`) is checked before any work starts. It is never the input (by path, symbolic link or hard link), never the same file as another output, and an existing file is replaced only with `--force`. Files are written to a temporary file and renamed when complete. Two bugs found in review before release are fixed: `scan --json` and `discover --report/--json` could overwrite the input dataset, and `clean --verify-text` succeeded when a changed page could not be parsed. Both have regression tests.
- `webleakaudit.write_report` and the new `write_json` refuse to replace an existing file unless `force=True`, and accept `protect=[dataset_path]`.

**Verified** (author's machine, macOS arm64, Python 3.15.2; see `docs/VALIDATION_V0_2.md`)
- 66 tests pass. A fresh clone installs and the quick start runs.
- On WebMainBench, `discover` finds the documented markers; after `clean` it finds none. On Google Trends it finds the `__label` attribute. On eight other datasets it flags no unknown feature, where a plain "F1 of at least 0.95" rule would give nine false alarms on three of them. With the markers renamed to random names, `discover` flags them at 100% and 58% coverage, not at 30%.
- GitHub Actions results for Python 3.12 to 3.15 are in the Actions tab.

**Limits**
- The thresholds were set after looking at the validation datasets, so the false-alarm numbers are in-sample. No independent user has tried the tool yet.
- Leaks that cover only a minority of pages are listed but not flagged.
- Only two documented annotation tools are recognised by name. HTML in JSONL only.
- Not in this version, and not planned: PyPI package, GitHub Action, Hugging Face demo, other input formats.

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
