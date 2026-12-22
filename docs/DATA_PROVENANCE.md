# Data provenance and redistribution

This repository contains no page HTML, no page text and no reference text from WebMainBench or any other source, and no model weights. The table lists every data-like file.

## 1. What is in the repository

| File | What it is | Made by | Third-party content |
|---|---|---|---|
| `demo/demo.jsonl` | Six invented pages with annotation markers added by `demo/make_demo.py` | `demo/make_demo.py` | None. All text is invented. |
| `results/wmb545_per_page.csv` | 545 rows. Per page of the WebMainBench-545 subset: a pseudonymous page identifier, a pseudonymous host identifier, and word F1 for our model, trafilatura, Readability.js and Dripper with trafilatura fallback on original, partly cleaned and fully cleaned HTML | `scripts/export_scores.py` | Scores only. No identifiers or host names of the source pages (section 2). |
| `results/dose_response_per_page.csv.gz` | 140,610 rows: replicate, contaminated share, wrapper encoding, condition, pseudonymous page identifier, word F1 | `scripts/export_scores.py` | Scores only. Pages come from WebMainBench-545. No original identifiers. |
| `results/plugin_elements_audit.txt` | Counts of translation-plugin matches and the names (not values) of the most common custom tags and `data-*` attributes in two audited files | `scripts/audit_plugin_elements.py` | Generic markup names only. Example lines with attribute values and style text were removed. |

## 2. Pseudonymous identifiers

The original page identifiers (UUIDs from WebMainBench) and the original host names do not appear anywhere in this repository or its Git history.

- Page identifier: `pg_` followed by 12 hexadecimal characters. Host identifier: `h_` followed by 10.
- Each is the first characters of HMAC-SHA256 of the original value, computed with a secret key that is not published. The same original value always gets the same pseudonym, in both tables. So pages stay paired across conditions and replicates, and pages from one host share one host identifier. Grouped bootstraps and paired differences give the same point estimates as with the originals.
- The mapping from original to pseudonym is kept privately by the owner. It is not part of the release. Without the key, the pseudonyms cannot be reversed or recomputed from public identifiers.
- Rows are ordered by condition and then by pseudonym. The row order carries no information about the original order of the pages.
- Pseudonymisation protects the identifiers. It does not stop someone from linking the tables to the public benchmark by re-running our pipelines and matching score vectors. We consider that acceptable, because the scores themselves are the result we publish.

## 3. Licence review of the sources behind the tables

Read on 2026-12-22 from the official repositories and dataset card. This is a record of what the sources say. It is not legal advice, and a licence statement on a repository does not by itself settle who owns the text of crawled pages.

| Source | What the source says | What we release from it |
|---|---|---|
| WebMainBench (dataset card and repository) | Apache-2.0 on the card and in the repository. Neither separates rights in the crawled pages from rights in the annotations. | Scores and pseudonymous identifiers. No page content. |
| `WebMainBench_100.jsonl` (MinerU-HTML repository) | Same Apache-2.0 repository and the same caveat. | Marker counts only (`docs/PUBLIC_RECORD.md`). |
| WCXB | CC-BY-4.0 for the dataset including HTML and ground truth. Attribution required. | Training only. Nothing released. |
| ScrapingHub article-extraction-benchmark | MIT. | Training only. Nothing released. |
| Eight-dataset archive of the 2023 reproducibility study (CleanEval, CETD, Dragnet, L3S-GN1, Google-Trends-2017, Readability, ScrapingHub) | The hosting repository is Apache-2.0. Its README states no licence for the contained datasets. | Training only. Nothing released. |

Conclusions for this release:
1. Nothing that these licences or the repositories' terms are about (HTML, page text, reference text, annotations) is redistributed. The tables hold measurements we computed, plus pseudonymous keys.
2. Training-only sources cause no redistribution question. WCXB asks for attribution, so we credit it here and in the README.
3. We release only scores for WebMainBench-545, under pseudonyms. We think aggregate and per-page scores are measurements, not copies of the data.
4. The benchmark owners' licence statements may change. Re-check before release.

Credits: WebMainBench and MinerU-HTML (opendatalab), WCXB (Murrough Foley), ScrapingHub article-extraction-benchmark, and the 2023 study by Bevendorff et al. for the eight-dataset archive.

## 4. Licence of this repository

Code and the derived tables in this repository: Apache-2.0 (see `LICENSE`, unchanged standard text). Third-party benchmarks keep their own terms. Nothing here grants rights in them.

## 5. Checksums

`SHA256SUMS` lists the files in `results/` and `demo/`. Check with `shasum -a 256 -c SHA256SUMS` (macOS) or `sha256sum -c SHA256SUMS` (Linux). The tests also check them. The figures are not listed because they are redrawn from the tables and may differ in minor ways between Python versions.
