# Reproducing

## What can be reproduced today
Score verification, not retraining. The tables in `results/` are the output of a larger private project. Every number in the README can be recomputed from them. The 42 models cannot be rebuilt from this repository ([what that would need](docs/REPRODUCE_FROM_SCRATCH.md)).

## Light path (packaged and tested)
Python 3.12 or later is needed by the pinned numpy 2.5.5; lxml 6.2.1 is also pinned (`requirements.txt`). Tested versions are listed below. The audit and strip scripts need only the standard library.

1. `python -I -B -m unittest discover -s tests`: the unit tests.
2. `python -I -B scripts/verify_headline.py`: recomputes 8 WebMainBench-545 means, both headline differences, 36 dose-response cells and 4 pipeline-control cells from `results/`. They match the project log within 0.0006. Bootstrap intervals (hosts, 20,000 draws, fixed seed) can differ from the logged ones in the third decimal.
3. `python -I -B scripts/make_figures.py`: redraws the figures.
4. `shasum -a 256 -c SHA256SUMS` (or `sha256sum -c SHA256SUMS`): checks the released tables.
5. The demo commands in the README.
6. With your own copy of the benchmark: `audit_markers.py`, `marker_only_f1.py` (we get 0.9621 and 0.7563 on the 545-page subset) and `strip_markers.py --check-all` (visible text identical on all 545 pages in our run).

## What has been tested, and where
Tested on the author's machine (macOS arm64, Python 3.15.2): tests, verification and demo from a fresh clone in a new virtual environment holding only numpy 2.5.5 and lxml 6.2.1. The GitHub Actions workflow (`.github/workflows/ci.yml`) runs the tests, headline verification, demo and figure redraw on Python 3.12, 3.13, 3.14 and 3.15 on Ubuntu x86_64. Its current result is on the repository's Actions tab. Not tested on Windows, on macOS other than the author's machine, or on Python versions outside 3.12 to 3.15.

## Heavy path (not packaged)
See [docs/REPRODUCE_FROM_SCRATCH.md](docs/REPRODUCE_FROM_SCRATCH.md). Not tested from a clean checkout.
