# How WebLeakAudit decides

## Scan (known artifacts)

`scan` searches the raw HTML of each page for the signatures in `src/webleakaudit/signatures.py`. Each signature has a pattern, a plain-language explanation, a source and a flag that says whether removal is safe. The patterns look for attributes (`cc-select=`), class tokens (`mark-selected` inside a `class` attribute), tags (`<marked-text`) and a style block with a known id. Plain text that mentions a name without attribute or tag syntax is not counted.

The exit status is 1 when an annotation signature appears on at least 1% of pages (`--min-share`). Plugin residue (Immersive Translate) is reported but never fails a run, because it is not a label leak.

## Discover (unknown features)

For each page the tool parses the HTML with lxml, drops `script`, `style` and `noscript`, and lists features for every element:

| Feature | Example |
|---|---|
| tag | `<article>` |
| attribute name | `cc-select` |
| class token | `entry-content` |
| short attribute value (up to 24 characters, lowercased) | `role=main` |

Features present on fewer than 10% of the pages are not scored. For every other feature, the text under the outermost elements that carry it is compared with the reference text. The metric is word F1 (lowercase, `\w+` tokens, bag of words). The tool also scores the text of the whole page, as a bar to beat.

For each feature it computes:

- **coverage**: share of pages where the feature is present and has text;
- **reference F1**: mean F1 on those pages;
- **dataset-wide F1**: the same, counting 0 on pages without the feature;
- **lift**: mean of (feature F1 minus whole-page F1) on those pages;
- **hosts** and **host agreement**: number of hosts, and the share of hosts whose mean F1 reaches the threshold;
- **discovery and validation statistics**: the same numbers on two halves of the hosts, split by a hash of the host name. Without host information the split is by page.

Features that recover the same text on at least 95% of the same pages are merged into one row.

### Classification

| Class | Rule |
|---|---|
| known | The feature name matches a documented signature. Shown even when its F1 is low, because an artifact can be present without recovering much text. |
| review | Not known, and it passes every check in the table below on all pages and on both host halves. |
| high F1, not flagged | Mean F1 at least 0.90, but at least one check fails. The report lists which. |
| other | Everything else. The report shows the next best few. |

| Check | Default | Setting |
|---|---|---|
| coverage | at least 50% of pages | `Policy.min_coverage` |
| reference F1 | at least 0.90 | `Policy.min_f1` |
| lift over the whole page | at least 0.15 | `Policy.min_lift` |
| hosts | at least 5 | `Policy.min_hosts` |
| host agreement | at least 80% of hosts reach the F1 threshold | `Policy.min_host_agreement` |
| both host halves | coverage 40%, F1 0.85, lift 0.10 | `Policy.validate_*` |

These defaults are a judgement, not a result. They were set by reasoning about what ordinary content containers look like (a minority of sites, little gain over the whole page) and checked on the datasets in [VALIDATION_V0_2.md](VALIDATION_V0_2.md), which were also used to look at false alarms. Change them with `webleakaudit.Policy`.

### What "review" means

It means: this feature predicts the reference on most pages and most hosts, better than the whole page does, and it keeps doing so on hosts it was not selected on. Two explanations are common. One is an annotation trace. The other is a container that every page of your data source shares, such as a CMS template. The report shows example markup, the reference text and the recovered text. You decide.

## Clean

`clean` removes only signatures marked removable. It works on the raw HTML string with patterns, so the rest of each HTML string stays unchanged. With `--verify-text` it parses the original and the cleaned page with lxml and compares the visible text (everything except script and style). If a single page differs, it stops and writes nothing. A pattern that matches inside visible text, such as a code sample showing `cc-select="x"`, is caught this way.

With `--verify-text`, every changed page must be parsed in both versions. A page that cannot be parsed (for example one that is empty after cleaning) counts as unverified, so the command stops and writes nothing.

## Output files

Every file the tool writes (`clean --output`, `--json`, `--report`) follows the same rules. It is never the input file, whether named by path, symbolic link or hard link. It is never the same file as another output. Its folder must exist. An existing file is replaced only with `--force`. All paths are checked before any work starts. The file is written to a temporary file in the same folder and renamed into place only when it is complete, so a failed or interrupted run leaves nothing behind.

## Report

`--report FILE` writes one self-contained HTML file. All page text and markup is HTML-escaped. The file has a content security policy that blocks network access, and two inline scripts: the results as JSON, and a table sorter. Examples contain text from your pages. Use `--no-examples` before sharing a report outside your team.

## JSON

`--json FILE` writes the same results, with `schema_version`. Keys are stable within a schema version: `pages`, `hosts`, `candidate_features`, `whole_page_f1`, `policy` and `features` (each with `feature`, `label`, `classification`, `coverage`, `f1`, `whole_f1`, `lift`, `hosts`, `host_agreement`, `discovery`, `validation`, `members`, `why`).

## Adding a signature

Add an entry to `SIGNATURES`: a detection pattern, a pattern for the feature name `discover` produces, a removal function if removal is safe, and a short explanation. Add a test in `tests/test_webleakaudit.py`. Do not mark a signature removable unless removing it cannot change visible text.
