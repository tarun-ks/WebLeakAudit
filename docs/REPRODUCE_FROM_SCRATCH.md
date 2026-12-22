# Reproducing the training experiment from scratch: what is needed

Status on 2026-12-22: **not packaged and not tested from a clean checkout.** The light path (`scripts/verify_headline.py`, the audit, the strip script, `scripts/marker_only_f1.py`, the tests) is packaged and tested. The numbers in `results/` were produced by a larger private project. This file lists what an outside researcher would need to rebuild them.

## 1. Data (each user downloads from the official source; none is redistributed here)
- WebMainBench, full file and the 545-page subset (the subset is the file we call `WebMainBench_545.jsonl`). Source: the opendatalab WebMainBench release.
- Nine other training sources used by the final model (WCXB, ScrapingHub article extraction benchmark, Webis sets, and the others listed in `docs/DATA_PROVENANCE.md`).
- Licences of the crawled pages are unknown, so none of this data is part of the release.

## 2. Code that produced the results (in the private project, not in this repository)
| Stage | Script | Output |
|---|---|---|
| DOM feature extraction and page caches | `dom.py`, `trafeat.py`, `lexcv.py`, `loso.py`, `exp.py` | `out/cache_*.pkl` (31 GB for all of `out/`) |
| Marker interventions for the 545 pages | `s24_score.py`, `s25_score.py` | `out/s25*` |
| Dose-response pools, cells, synthetic wrapped sets | `s28_build.py` | `out/s28/*.pkl` (12 GB) |
| Training and scoring of 42 models plus the pipeline control | `s28_run.py R SPEC ...`, `s28_score.py` | `out/s28_results.jsonl`, `out/s28/res_*.pkl` |
| Per-page export to the CSVs in `results/` | `scripts/export_scores.py` (in this repository) | `results/*.csv*` |

The runner needs the whole project layout. We did not clean it, remove absolute paths, or document it for outside use.

## 3. Side inputs that must be rebuilt first
- trafilatura outputs for every page, original and cleaned HTML.
- Readability.js outputs (Node, readability and jsdom), original and cleaned HTML.
- Dripper outputs, with and without trafilatura fallback (needs the MinerU-HTML model and a GPU or long CPU time). We did not rerun Dripper. Our Dripper numbers use outputs we computed once.

## 4. Protocol the rebuild must follow
- Three replicates (R = 1, 2, 3) with the seeds listed in Amendment 28 (page cap seed R, lexical seed 10+R, tree seed 20+R, contamination salt `dose` plus 30+R).
- Contamination levels 0, 25, 50, 100% of WebMainBench training pages, nested by crc32 rank.
- Wrapper encodings `unk`, `div`, `ded`, `rand`.
- A pipeline control (R = 0, old settings, 100%) must reproduce the logged values before anything else is scored: P1W1 0.9102, P0W0 0.8377 (tolerance 0.0005), N0 0.8832, N1 0.8940.

## 5. Environment
- Python 3.15.2, numpy 2.5.5, lxml 6.2.1, plus scikit-learn (HistGradientBoostingClassifier, HashingVectorizer, SGDClassifier) and trafilatura, as used in the private project. Project versions: scikit-learn 1.10.0, scipy 1.18.1, trafilatura 2.4.0. The full project virtual environment lists more packages than `requirements.txt` here. It is not released.
- Run time: the 42 model fits are the main cost. We did not time a rebuild on a clean machine.
- Disk: about 43 GB for caches and outputs.

## 6. What a researcher gets without any of this
Per-page word F1 for every model and condition (`results/dose_response_per_page.csv.gz`, 311,148 rows) and for the four systems on 545 pages (`results/wmb545_per_page.csv`). These let anyone check the aggregation, the intervals and the table in the README, but not retrain.

## 7. Work needed before we can call retraining reproducible
1. Copy only the scripts above into a clean tree, remove absolute paths, pin every package.
2. Write a data download script that checks hashes (user-run, with approval).
3. Run the pipeline control, then one replicate, from a clean checkout on another machine.
4. Decide whether to release trained weights (we currently do not).
