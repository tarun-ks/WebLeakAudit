# Research findings: annotation artifacts in WebMainBench (WebLeakAudit 0.1.0-beta)

**How much of a benchmark's answer is already in its input?**
A reproducible audit of annotation artifacts in the HTML of a web content extraction benchmark (WebMainBench), and of what they did to one trained extraction model.

*Findings of release 0.1.0-beta.* One model family, one benchmark. No page HTML, no page text and no model weights are included. Page and host identifiers in the tables are pseudonymous ([how](DATA_PROVENANCE.md)).

- **0.9621** word F1: text inside the annotation-marked elements, read as an answer, against the reference text (545 pages). No model involved.
- **73% smaller advantage**: our model's lead over trafilatura falls from +0.0402 to +0.0107 word F1 when training and scoring both use cleaned HTML.
- **42 trained models** (3 replicates): the effect of the markers grows with the share of contaminated training pages.
- **545 of 545 pages**: visible text is unchanged by the cleaning script.

```
python -I -B scripts/audit_markers.py demo/demo.jsonl
```

## Why this exists
The HTML in WebMainBench carries traces of the annotation tool: the attribute `cc-select="true"`, the class token `mark-selected`, a `<style id="cc-extraStyle">` block, and wrapper tags `marked-text` and `marked-tail`. The wrapper tags and `data-anno-uid` were reported publicly in 2026 ([issue 68](https://github.com/opendatalab/WebMainBench/issues/68)) and are removed by default in the package evaluator ([pull request 70](https://github.com/opendatalab/WebMainBench/pull/70)). The other markers are not. A model that reads class words and tag types can learn them. We do not claim to have found the artifact first. See [what is already public](PUBLIC_RECORD.md).

## 1. Run the audit (no download, about a second)
Python 3.12 or later is required by the pinned numpy. Tested: Python 3.15.2 on macOS arm64 (author). The GitHub Actions workflow covers Python 3.12 to 3.15 on Ubuntu x86_64 (see the Actions tab for the current result). The audit and strip scripts use no packages. The rest need `pip install -r requirements.txt`.

```
python -I -B scripts/audit_markers.py demo/demo.jsonl
python -I -B scripts/marker_only_f1.py demo/demo.jsonl
python -I -B scripts/strip_markers.py demo/demo.jsonl cleaned_demo.jsonl
python -I -B scripts/audit_markers.py cleaned_demo.jsonl      # all counts now zero
```

The demo is six invented pages. For the real benchmark, download the file from its official source and pass its path instead. On the 545-page subset `marker_only_f1.py` gives 0.9621 (0.7563 if only markers on elements that survive wrapper removal are counted). On the official 100-page file every page carries `cc-select`, `data-anno-uid`, `mark-selected` and `cc-extraStyle`.

`strip_markers.py` refuses to overwrite its input, writes through a temporary file, and with `--check-all` confirms that visible text is unchanged (545 of 545 pages in our run). It does not remove translation-plugin markup.

## 2. The 73% figure: what was compared
The figure compares two complete pipelines, each retrained for its input.

> Cleaning the annotation artifacts from both the training pages and the evaluation pages reduced our model's measured advantage over trafilatura on WebMainBench-545 by about 73%, from +0.0402 to +0.0107 word F1 (95% host-bootstrap interval for the second value about +0.001 to +0.020, so the lower bound is close to zero).

| Pipeline | Our model | Trafilatura | Advantage |
|---|---|---|---|
| Trained and scored on original HTML | 0.9102 | 0.8700 | +0.0402 |
| Trained and scored on fully cleaned HTML | 0.8877 | 0.8771 | +0.0107 |

Trafilatura is not trained. It moves only when the wrapper tags and the style block are removed, not when attributes and classes are.

![Advantage over trafilatura: matched pipelines and frozen model](../figures/fig1_advantage.svg)

**Frozen-model intervention (panel b, a different question).** Here the model is trained once on original pages and not retrained. We change only what it is shown. With markers removed and wrappers kept it scores 0.0418 below trafilatura (mean of three replicates). On fully cleaned pages it is 0.0081 above. These are the 100%-contaminated models of section 3, and they take trafilatura and Readability.js outputs from the pass-1 pages as input features.

## 3. Training contamination, three replicates
We trained models with 0, 25, 50 and 100% of the WebMainBench training pages left contaminated. All three replicates are drawn below.

![Training contamination versus marker dependence](../figures/fig2_dose_response.svg)

| Contaminated training pages | 0% | 25% | 50% | 100% |
|---|---|---|---|---|
| Wrapper-bound marker effect on WebMainBench-545 | -0.0002 | +0.0245 | +0.0464 | +0.0677 |

At 100% the effect is +0.059, +0.079 and +0.065 in the three replicates, so the size differs between replicates. The direction is the same in all three.

Check every number above:

```
python -I -B scripts/verify_headline.py     # ends with ALL CHECKS PASSED, exit code 0
python -I -B scripts/make_figures.py        # redraws both figures from the tables
```

## What this shows and what it does not
Shows, for one model family (histogram gradient boosting with a hashed lexical model): a model trained on pages with markers learns them; its advantage over a rule-based baseline mostly disappears when training and scoring both use cleaned pages; and the marker effect on WebMainBench-545 grows with the contaminated share of training data.

Does not show: that any published benchmark score depends on the markers (we did not run the official evaluator); that other model families behave the same; anything about pages from other datasets; that tag identity is the mechanism (our representation test is mixed).

## Limits
One model family and one benchmark. Retraining the 42 models is not packaged ([what a rebuild needs](REPRODUCE_FROM_SCRATCH.md)). Translation-plugin markup (Immersive Translate) is on 29.7% of the 545 pages and 45% of the official 100 pages. We found no translated text inside annotated regions and did not test whether it affects any extractor.

## Tests and CI
```
python -I -B -m unittest discover -s tests
```
The tests cover the strip safety rules (same file, symlink, hardlink, overwrite, bad input), text preservation, audit counts, marker-only F1, the verify script's exit codes, figure generation, checksums, and the absence of internal files. A GitHub Actions workflow runs them, the headline verification, the demo and the figure redraw on Python 3.12 to 3.15 (Ubuntu). Other operating systems are untested.

## Repository map
- `scripts/`: `audit_markers.py`, `strip_markers.py`, `marker_only_f1.py`, `verify_headline.py`, `make_figures.py`, `audit_plugin_elements.py`, and `export_scores.py` (producer of the tables; needs our private project layout, included for transparency).
- `results/`: per-page score tables (pseudonymous identifiers) and the plugin audit. Checksums in `SHA256SUMS`.
- `figures/`: the two figures (SVG).
- `demo/`: six invented pages and the script that made them.
- `docs/`: [public record](PUBLIC_RECORD.md), [data provenance](DATA_PROVENANCE.md), [reproducing from scratch](REPRODUCE_FROM_SCRATCH.md), [follow-up research tasks](FOLLOW_UP_RESEARCH_TASKS.md), [experimental protocol](EXPERIMENTAL_PROTOCOL.md), [train and evaluation overlap checks](TRAIN_EVAL_OVERLAP.md).
- [REPRODUCE.md](../REPRODUCE.md), [RELEASE_NOTES.md](../RELEASE_NOTES.md), [CITATION.cff](../CITATION.cff).

## Licence
Code and derived tables: Apache-2.0 (`LICENSE`, unchanged standard text). The result tables contain pseudonymous identifiers and scores only, no page content. Rights in the benchmark pages and in the datasets behind the tables are separate and are not granted by this licence ([licence review](DATA_PROVENANCE.md)). To cite this work, see `CITATION.cff`.
