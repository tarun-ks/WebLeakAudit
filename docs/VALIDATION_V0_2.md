# Validation of webleakaudit 0.2 (development)

Run on 2026-12-23 on local copies of public datasets. None of the data is in this repository. Pages were sampled with seed 0, at most 200 pages per dataset (all pages for the 545-page run). Reference text is the dataset's own main-text field. The numbers can be repeated on your own copies with `webleakaudit discover`.

## 1. Does it find real artifacts, and only those?

| Dataset | Pages (hosts) | Known artifact found | Unknown features flagged for review | High-F1 features listed but not flagged | Plain "conditional F1 at least 0.95" rule would flag |
|---|---|---|---|---|---|
| WebMainBench-545, original | 200 (159) | cc-select group (F1 0.972, lift +0.27), data-anno-uid, marked-wrappers | 0 | 0 | 0 (the markers) |
| WebMainBench-545, pass 1 (attributes removed, wrappers kept) | 200 (159) | marked-wrappers only | 0 | 0 | 0 |
| WebMainBench-545, fully cleaned | 200 (159) | none | 0 | 0 | 0 |
| Google Trends 2017 | 179 (not known) | `__label` (F1 0.973, lift +0.35) | 0 | 0 | 0 |
| CETD | 200 (not known) | none | 0 | 8 | 5 |
| CleanEval | 200 (not known) | none | 0 | 2 | 0 |
| CleanPortalEval | 69 (not known) | none | 0 | 3 | 2 |
| Dragnet | 200 (not known) | none | 0 | 0 | 0 |
| L3S-GN1 | 200 (not known) | none | 0 | 0 | 0 |
| Readability | 115 (not known) | none | 0 | 2 | 0 |
| ScrapingHub article extraction | 181 (126) | none | 0 | 3 | 2 |
| WCXB development split | 200 (196) | none | 0 | 1 | 0 |

The last column counts features that are not documented artifacts and reach a mean F1 of 0.95 or more on at least 15% of pages. A simple ranking by conditional F1, as in our earlier exploration script `audit_lift.py` (not part of this repository), puts these features at the top. They are ordinary content containers such as `articlePage`, `entry-content`, `itemprop=articlebody` and `id=content`. The tool lists them under "high F1 but not flagged" and says why: they are present on 10% to 47% of pages, or gain little over the whole page. The nine that the simple rule flags are on 15% to 47% of pages. The rule would have raised nine false alarms on three datasets. The tool raised none.

Caveats on this table:

- We chose the thresholds after looking at these datasets' conditional-F1 rankings. The zero false alarms are therefore in-sample. They are not an independent test. The WCXB test split is locked by our project protocol and was not used.
- Seven datasets have no URL field, so the host checks used pages. Host-based checks are weaker there.
- The Google Trends result is a documented signature, so it shows detection by name, not discovery.

## 2. Does it find an artifact it has never heard of?

We renamed all WebMainBench markers to random names in 300 pages (cc-select, mark-selected, data-anno-uid, the wrapper tags and the style id). We then put the renamed markers on a share of the pages and used the cleaned version of the other pages.

| Share of pages with renamed markers | `scan` (names) | `discover` |
|---|---|---|
| 100% | nothing found, as expected | renamed attribute flagged for review (F1 0.970, lift +0.25, 157 hosts) |
| 58% | nothing found | flagged for review |
| 30% | nothing found | listed as high F1, not flagged ("present on only 30% of pages") |

So discovery does not depend on names. It does depend on coverage. A leak on a minority of pages is listed, not flagged. Lower `Policy.min_coverage` if you want it flagged, and expect more review candidates.

## 3. Does cleaning keep the text?

`clean --verify-text` on the original WebMainBench-545 pages changed all 545 pages and reported no change in visible text on any of them. A scan of the cleaned file finds none of the documented annotation artifacts. Translation-plugin markup (30% of pages) stays, by design. A page whose visible text contains an artifact pattern is caught: the unit test makes `clean` stop and write nothing.

## 4. Speed and memory

Measured with `/usr/bin/time -l` on one laptop (macOS, Apple silicon, Python 3.15).

| Run | Wall time | Peak memory |
|---|---|---|
| `discover`, 545 pages of 760 KB average, all pages, with the second pass on cleaned pages | 23 s | 256 MB |
| `discover`, 200-page default sample, same data | 7 s | 142 MB |
| `discover`, 200 pages of other datasets | 1 to 5 s | 38 to 170 MB |
| `scan`, 545 pages | 1.8 s | 108 MB |
| `clean --verify-text`, 545 pages | 8.5 s | 178 MB |

Memory stays low because pages are parsed one at a time.

## 5. Tests

The package has 39 unit tests on synthetic pages (`tests/test_webleakaudit.py`). They cover signatures, `scan`, `clean` safety (same file, symbolic link, hard link, existing output, text change, a changed page that cannot be parsed), discovery of renamed markers, host-specific containers that must not be flagged, partial coverage, missing host information, sampling, determinism, report escaping of hostile page content, command line exit codes, and output-file safety for `scan`, `discover` and `clean` (the input is never overwritten by `--json` or `--report`, outputs may not point to the same file, existing files need `--force`). Two of these cases were found by an independent review before release.

## 6. Not done

- No independent users yet.
- Not tested on datasets with annotation tools other than the two documented ones.
- Not tested on JSON or non-HTML inputs.
- No comparison with a learned shortcut detector.
