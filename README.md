# WebLeakAudit

**Check whether your HTML extraction dataset contains its own answers.**

Datasets for web content extraction are built with annotation tools. Some tools leave traces in the HTML: an attribute on the selected elements, a class, wrapper tags. A model trained on such pages can read the label instead of learning to extract. WebLeakAudit finds these traces, explains them, and removes the documented ones without changing the visible text.

*Version 0.2.0b1, beta.* One command line tool and a Python API. It runs locally and uploads nothing.

## Try it in five minutes

You need Python 3.12 or later. In a clean folder, with a virtual environment:

```
python -m venv .venv && . .venv/bin/activate
git clone https://github.com/tarun-ks/WebLeakAudit && cd WebLeakAudit
pip install .
```

Then run the three commands on the sample data:

```
webleakaudit scan demo/sample.jsonl
webleakaudit discover demo/sample.jsonl --reference-field reference --report report.html
webleakaudit clean demo/sample.jsonl --output cleaned.jsonl --verify-text
```

`pip install .` installs the one dependency, `lxml`, and downloads it if needed. `scan` and `discover` exit with status 1 because the sample contains annotation artifacts. That is the intended result, and it is how a CI job fails. Add `--fail-on never` for a status of 0.

The tool never writes over the input file, and it never replaces an existing output file unless you add `--force`. If you run the commands twice, the second `discover` and `clean` stop with `exists ... (use --force to replace it)`. Add `--force` or delete the old files.

`demo/sample.jsonl` has 60 invented pages. Open `report.html` in a browser, or look at [a finished report](docs/sample_report.html). Without installing, run `PYTHONPATH=src python -m webleakaudit scan demo/sample.jsonl` from the repository root (needs `lxml`).

The scan on the sample says:

```
KNOWN ANNOTATION ARTIFACTS
  Artifact                                         Pages  Occurrences
  attribute cc-select                               100%          240
  class token mark-selected                         100%          240
  ...
Verdict: annotation artifacts present.
```

The `discover` step needs the reference text and says:

```
KNOWN ANNOTATION ARTIFACTS
  attribute cc-select       100%    20 hosts   Ref F1 1.000   Lift +0.25   (+3 same text)
REVIEW RECOMMENDED
  none
HIGH F1 BUT NOT FLAGGED (ordinary content features)
  <article>                  25%     5 hosts   Ref F1 1.000   Lift +0.25
      not flagged: present on only 25% of pages (a leak candidate needs 50%)
```

## Who it is for

- **Benchmark builders.** Run `scan` before you release a dataset. Use `--fail-on known` (the default) to fail a CI job when a documented artifact is present.
- **People who train or evaluate extractors.** Run `scan` and `clean` on your own copy of a dataset before you train.
- **Anyone with a new dataset.** Run `discover` to see which HTML features recover the reference text across many pages and sites, and decide by looking at the evidence.

## What the three commands do

| Command | Needs | What it does |
|---|---|---|
| `scan` | the HTML field | Counts documented annotation artifacts and translation-plugin residue. Explains each one. |
| `discover` | HTML and reference text | Enumerates tags, attributes, class tokens and short attribute values. Scores each by how well the text under it matches the reference. Sorts them into known artifacts, review candidates and ordinary content. Writes an HTML or JSON report. |
| `clean` | the HTML field | Writes a new file without the documented removable artifacts. With `--verify-text` it checks that the visible text of every changed page is identical, and writes nothing if it is not. |

Input is JSONL, one page per line, with an `html` field. Other field names are set with `--html-field`, `--reference-field`, `--url-field` and `--host-field`. A reference stored as Markdown needs `--reference-markdown`. Without a URL or host field the cross-site checks use pages instead of hosts, and the report says so.

## Why a high score is not an accusation

Many ordinary features recover the answer well on the pages that have them. A `<article>` element or a class such as `entry-content` can reach an F1 above 0.95. That is how those sites are built, not a leak. A tool that fails on "high F1" would raise false alarms.

`discover` therefore only says **review recommended** when an unknown feature passes all of these checks:

1. It is present on at least half of the pages.
2. It recovers the reference at least 0.15 F1 better than the whole page text does.
3. It does so on at least five hosts, and reaches F1 0.90 on most of them.
4. The same holds on hosts that were held out when the feature was chosen.

Only features with a documented signature are called **known artifacts**. Unknown features are never removed. The thresholds are settings, not laws: see [how it works](docs/HOW_IT_WORKS.md).

## What we checked

Details are in [docs/VALIDATION_V0_2.md](docs/VALIDATION_V0_2.md).

- On the original WebMainBench-545 pages, `scan` and `discover` find the annotation markers. On the same pages with all documented markers removed, they find none.
- On the Google Trends 2017 dataset, `discover` finds the `__label` attribute.
- On eight other extraction datasets, `discover` flags no unknown feature. A plain "conditional F1 of at least 0.95" rule would have raised nine false alarms on three of them.
- With the WebMainBench markers renamed to random names, `scan` finds nothing, as it must, and `discover` still flags the renamed marker when it is on more than half of the pages (tested at 100% and 58%). At 30% of pages it is listed as a high-scoring feature but not flagged.
- A run on 545 pages took 23 seconds and 256 MB. A run on a sample of 200 pages takes about 3 to 5 seconds.

## Limits

- It only sees HTML features it can enumerate: tags, attributes, class tokens and short attribute values. It does not see features that need a model, such as position or text style.
- Partial leaks are easy to miss. A marker on 30% of pages is listed but not flagged by default.
- A content container shared by all pages of one source, such as a CMS template, can be flagged for review. The report says so and shows evidence.
- The checks use word F1 against your reference. A noisy reference weakens them.
- The documented signatures cover WebMainBench and the Google Trends 2017 dataset. Other annotation tools are found by `discover` or not at all.
- It has not been tested by independent users yet.
- The thresholds were set after we looked at the datasets above. The false-alarm numbers are not an independent test.

## Python

```python
import webleakaudit as wla
wla.scan("data.jsonl")
result = wla.discover("data.jsonl", reference_field="main_text")
wla.write_report(result, "report.html")
wla.clean("data.jsonl", "cleaned.jsonl", verify_text=True)
```

## The research behind it

The tool grew out of an audit of WebMainBench. The findings, the tables and the reproduction steps are in [docs/RESEARCH_FINDINGS.md](docs/RESEARCH_FINDINGS.md). Nothing there changed in this version.

## Development

```
python -I -B -W error::ResourceWarning -m unittest discover -s tests
```

CI runs the tests on Python 3.12 to 3.15.

Feature development is paused. Bug reports with a minimal example are welcome as GitHub issues.

## Licence and citation

Apache-2.0 (`LICENSE`). The tables in `results/` contain scores and pseudonymous identifiers only, no page content. Benchmarks keep their own terms ([review](docs/DATA_PROVENANCE.md)). To cite this work, see `CITATION.cff`.
