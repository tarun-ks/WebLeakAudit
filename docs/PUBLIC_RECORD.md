# What is already public, and what we checked

Everything here was read from public pages and repositories on 2026-12-22 and may be out of date. Where a detail was read second-hand (through a summarising reader), it is marked "second-hand" and should be opened before it is cited. We did not run any official evaluation code. We did not do a full literature review, so this page makes no novelty claim.

## 1. The two official evaluation paths (as read)

**MinerU-HTML evaluation scripts (the paper metric).** The scripts read the JSONL file and pass its `html` field to each baseline extractor unchanged (trafilatura, readability, magic-html, resiliparse wrappers). None of the files we read mentions `cc-select`, `data-anno-uid`, `mark-selected`, `marked-text`, `marked-tail` or `cc-extraStyle`. The MinerU-HTML model input is built by `simplify_html.py`, which drops `style`, `script`, `head` and similar tags, keeps only `class` and `id` on paragraphs, and clears `cc-select`. The class token `mark-selected` is kept if present. We did not read every file (the other baseline wrappers and the prompt and parsing code were not read). Second-hand.

**WebMainBench package evaluator.** Pull request 70 (merged 2026-06-13) makes `BaseExtractor.extract` remove the tags `marked-tail`, `marked-text`, `marked-inline` and the attribute `data-anno-uid` by default. As we read `html_cleaner.py`, it does not remove `cc-select`, the class token `mark-selected` or the `cc-extraStyle` style block. Second-hand.

## 2. Public reports about the markers

| Item | Date | Content |
|---|---|---|
| [opendatalab/WebMainBench issue 68](https://github.com/opendatalab/WebMainBench/issues/68) (open) | 2026-04-07 | The 545-page subset was saved with annotation plugins active. `marked-text` on 94.7% and `marked-tail` on 96.5% of pages, `data-anno-uid` on all, translation-plugin elements on 30.6%. The reporter measured a trafilatura score change after stripping. |
| [pull request 70](https://github.com/opendatalab/WebMainBench/pull/70) (merged) | 2026-06-13 | Package evaluator strips wrapper tags and `data-anno-uid` by default. |
| [issue 71](https://github.com/opendatalab/WebMainBench/issues/71) (open) | 2026-06-23 | Lists wrapper tags among ground-truth problems. A later comment counts `cc-select` still present in 444 of 445 rows with blank `main_html`. |
| Dataset card | current | The `html` field "carries `cc-select`" on annotated regions. |

Our counts agree with issue 68: 516 of 545 pages with `marked-text`, 526 with `marked-tail`.

## 3. Other projects that noticed the markers (checked against primary text)

| Source | What it does | What it does not do |
|---|---|---|
| goodfetch (repository README and code) | Strips the `cc-extraStyle` block, `cc-select="true"` and the class `mark-selected` from benchmark HTML and calls the markers "the answer key". Its own scores are computed on unstripped HTML. | Keeps `data-anno-uid`. Its attribute pattern misses single-quoted values. No ablation, no measured effect. |
| Pulpie (work log) | An early gradient-boosting extractor was trained on WebMainBench with labels derived from `cc-select`. Train and test text overlap was 0.80 against 0.68 to 0.72 with honest labels. The log says its simplifier leaks `data-anno-uid` and `cc-select`. | No marker ablation, no clean-versus-original comparison. |
| "Extraction Changes the Route" (Web as Corpus 2026 paper, read in full) | Removes the `cc-select` attribute and the `cc-extraStyle` block before building extractor inputs. | Does not mention `marked-text`, `data-anno-uid`, `mark-selected` or contamination. |
| webstone | Calls the public `cc-select` attributes "an inherent benchmark cue". Second-hand. | No measurement. |

We found none that reports a training-contamination sweep, a transfer test on wrapped pages, or a before-and-after cleaning comparison for a learned extractor. Search engines handle rare tokens poorly, so this is weak evidence of absence. A citation-graph search (OpenAlex lists 16 works citing the Dripper paper) found no work on this topic among the abstracts we read.

## 4. The official 100-page file (our count, `scripts/audit_markers.py`)

File: `benchmark/WebMainBench_100.jsonl` from the MinerU-HTML repository (16,421,475 bytes, 100 rows). Counts on the `html` field:

| Pattern | Pages of 100 | Occurrences |
|---|---|---|
| `cc-select="true"` | 100 | 10,669 |
| `data-anno-uid` | 100 | 77,080 |
| class token `mark-selected` | 100 | 10,669 |
| `<marked-text` | 90 | 1,480 |
| `<marked-tail` | 92 | 3,373 |
| `<marked-inline` | 0 | 0 |
| `cc-extraStyle` style block | 100 | 100 |

Of the 10,669 class-marked elements, 2,023 are `marked-text` or `marked-tail` wrappers. All 100 pages are byte-identical to pages in our local copy of the full WebMainBench file, and 6 are in the 545 subset.

This shows that the file the evaluation script points to carries every marker we studied. It does not show that published tables were computed on this file, or that any published score depends on the markers.

## 5. Translation-plugin markup (`scripts/audit_plugin_elements.py`, output in `results/plugin_elements_audit.txt`)

| File | Pages | Pages with Immersive Translate markup | Plugin-class elements inside annotated subtrees |
|---|---|---|---|
| Official 100-page file | 100 | 45 | 20 elements on 3 pages (class-token matches; 40 elements of any plugin match on 5 pages) |
| Our copy of WebMainBench-545 | 545 | 162 (29.7%) | 212 elements on 18 pages (class-token matches; 1,686 elements of any plugin match on 34 pages) |

The markup is mostly injected `<style>` blocks and the attribute `data-immersive-translate-walked`. We found no translated-text wrapper (class containing "target") of 12 or more characters inside an annotated region, and none in the reference text. The check is class-based only. We did not test whether this markup affects any extractor, and our cleaning does not remove it.
