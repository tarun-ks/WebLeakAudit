# Training and evaluation overlap checks

Evaluation set: WebMainBench-545, the public 545-page subset of WebMainBench. Training pool: pages of the full WebMainBench file plus nine other sources. This page lists what we checked, what we found, and what we did not check. Page identifiers are not given, because the released tables use pseudonymous identifiers only.

All counts below were computed on 2026-12-22 from the original (unmodified) files of the WebMainBench release, by comparing identifiers, URLs and the SHA-256 of the `html` field. Nothing was changed by the cleaning passes in these comparisons.

## 1. WebMainBench-545 against the full WebMainBench file

| Check | Pages of 545 |
|---|---|
| Same `track_id`, same URL and byte-identical HTML as a page in the full file | **520** |
| Same `track_id` and URL as a page in the full file, but different HTML | 9 |
| `track_id` and URL absent from the full file | 16 |
| **Remaining pages (not identical)** | **25** (9 + 16) |
| Remaining pages whose HTML is identical to any page of the full file | 0 of 25 |

The full file holds 7,809 pages. 529 of the 545 pages share an identifier and a URL with a page in it. For the 520 identical pages the reference texts are paired: the 545 file carries `groundtruth_content` and the full file carries `convert_main_content`. The two references differ on 293 of the 520 pages, with a mean word F1 of 0.969 between them. We use `groundtruth_content` as the reference for every score in this repository.

## 2. Exclusion from training

The training pool for the WebMainBench part is built from the full file, and it drops every page whose `track_id` or URL matches a page of the 545 subset. The pool has 7,279 pages. The full file has 7,809 pages, so 530 pages were dropped: the 529 pages that share an identifier with the subset, and one further page that matches a subset URL but not a subset identifier and whose HTML differs.

Result of the check on the built pool:

| Check | Count |
|---|---|
| Subset identifiers present in the training pool | 0 of 545 |
| Subset URLs present in the training pool | 0 of 545 |
| Subset pages whose HTML is byte-identical to a pool page | 0 of 545 |
| The 520 identical pages present in the pool (by identifier) | 0 of 520 |
| The remaining 25 pages present in the pool (by identifier, URL or HTML) | 0 of 25 |

So the 520 pages that exist in the full file were excluded by construction and the check confirms it. The remaining 25 pages are not in the full file at all in identical form, so they cannot have entered the pool as copies. For nine of them the full file holds a page with the same identifier and URL but different HTML. That page is also excluded from training.

## 3. What this does not rule out

- **Same-site overlap.** Pages from the same host can be in both sets. After removing a leading `www.`, 158 of the 392 hosts of the 545 pages occur in the training pool (274 of the 545 pages). For the remaining 25 pages, 11 have a host that occurs in the pool. We did not remove same-host pages from training. Page-level independence holds. Site-level independence does not. Limit 8 in [EXPERIMENTAL_PROTOCOL.md](EXPERIMENTAL_PROTOCOL.md) records this.
- **Near duplicates.** We compared exact HTML hashes and exact URLs only. Pages that differ in small ways (templates shared across a site, re-crawls) were not searched for.
- **Other training sources.** The protocol set URL checks for the sources that carry URLs and exact text-hash checks against the training pool for the others. We did not repeat those checks for this release and report no counts for them.
- **Dripper.** The training data of the Dripper model are not known to us. Overlap between those data and WebMainBench-545 cannot be excluded.

## 4. How to repeat the check

You need the official WebMainBench full file and the 545-page file. Compare `track_id`, `url` and the SHA-256 of the `html` field between the two. You should find 520 identical triples, 9 shared identifier and URL pairs with different HTML, and 16 pages absent from the full file. The pseudonymous identifiers in this repository cannot be used for this, by design.
