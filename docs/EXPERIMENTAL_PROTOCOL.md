# Experimental protocol

This is the public summary of the experiments behind the tables in `results/`. It replaces an earlier excerpt of our working log. Numbers come from that log. Where this page and the tables differ, the tables are the record and `scripts/verify_headline.py` shows the difference.

Amendment and log numbers (for example "Amendment 25") refer to the private project log. The log is not part of this repository. Each experiment below says what was written down before the run and what was decided after.

## 1. Question and scope

Does a trained extractor learn the annotation artifacts that WebMainBench leaves in its HTML, and how much of its measured advantage over a rule-based baseline depends on them?

Scope: one benchmark (WebMainBench), one model family (a histogram gradient boosting tree decoder with a hashed lexical model). Nothing here shows that a published benchmark score depends on the markers. The official evaluator was not run.

## 2. Data

| Role | Data | Pages |
|---|---|---|
| Evaluation | WebMainBench-545 (the public 545-page subset) | 545 |
| Training | WebMainBench full file minus the 545 pages, plus nine other sources | 7,279 WebMainBench pages, up to 2,500 sampled per source |
| Transfer | Two synthetic wrapper-transfer sets from other sources, scored in the runs but not part of this release | not released |
| Side inputs | trafilatura (default settings), Readability.js, Dripper (MinerU-HTML) with trafilatura fallback | all evaluation pages |

Train and evaluation overlap is documented in [TRAIN_EVAL_OVERLAP.md](TRAIN_EVAL_OVERLAP.md). The nine other training sources and their licences are listed in [DATA_PROVENANCE.md](DATA_PROVENANCE.md). None of this data is redistributed.

**Metric.** Word F1 between extracted text and reference text. Both are lowercased and split into `\w+` tokens. Overlap is counted as a bag of words. The score is the mean over pages.

## 3. Systems

- **Our model.** For every text leaf of the DOM, features from the node, its parent and its grandparent: tag, hashed class words, depth, token counts, link density, sibling repetition, plus coverage by trafilatura and Readability.js outputs and a hashed lexical model. A histogram gradient boosting classifier with 300 iterations, learning rate 0.05, 63 leaves, output threshold 0.4. Training uses at most 2,500 pages per source. Weak leaf labels come from aligning the reference text to the page.
- **Baselines.** trafilatura (default), Readability.js, and Dripper with the trafilatura output as fallback when Dripper selects nothing. Each Dripper version is paired with the trafilatura output of the same HTML version.
- The model is retrained for each training condition. The configuration is not tuned during any experiment below.

## 4. Input states

| State | What is removed from the WebMainBench HTML |
|---|---|
| Original | nothing |
| Pass 1 | attributes `cc-select` and `data-anno-uid`; class token `mark-selected` (wrapper tags, style block kept) |
| Fully cleaned | everything of pass 1, the wrapper tags `marked-text` and `marked-tail` (children and text kept), and the style block `cc-extraStyle` |

Checks before use: same pages and fields, no marker string left in the HTML, and the visible text unchanged. The visible-text check was run on random samples (60 and 100 pages) when the passes were made, and on all 545 pages for `scripts/strip_markers.py --check-all`. Strings that occur only as escaped text inside textareas or titles are page text and stay.

Immersive Translate markup (on 162 of 545 pages) is not removed in any state.

## 5. Experiment 1: matched pipelines (Amendments 24 and 25)

**Declared before the runs.** Pass 1 first, as a control for attribute and class markers alone. Pass 2 second. No new pass bar. The fully cleaned column is the one to quote. The same settings are reused and the other nine sources are unchanged.

**Design.** Train the model on the training pool in a given state, score it on WebMainBench-545 in the same state. Trafilatura, Readability.js and Dripper run on the same state of the HTML.

| Pipeline | Our model | trafilatura | Advantage |
|---|---|---|---|
| Original training and scoring | 0.9102 | 0.8700 | +0.0402 |
| Pass 1 | 0.8884 | 0.8700 | +0.0185 |
| Fully cleaned | 0.8877 | 0.8771 | +0.0107 |

Readability.js on cleaned pages 0.8486. Dripper with fallback 0.9056 (original) and 0.9010 (cleaned).

The advantage falls by 73% (73.5% from the unrounded released scores). Trafilatura changes only when the wrapper tags and the style block go (0.8700 to 0.8771).

**Uncertainty.** The released script resamples hosts (392 pseudonymous hosts, 20,000 draws, fixed seed). Advantage on original pages +0.040 (95% interval +0.027 to +0.054). Advantage on cleaned pages +0.011 (+0.001 to +0.020). The lower bound is close to zero. The log reports +0.0002 to +0.0202 for the cleaned advantage from another bootstrap run. Bounds from different runs differ by about 0.001.

**Other results of the same passes.** In leave-one-source-out runs over ten sources, the macro advantage over trafilatura was +0.0046 with original WebMainBench training pages (6 of 10 sources won) and +0.0090 with cleaned ones (7 of 10). Cleaning the training pages did not hurt the other sources. The held-out WebMainBench fold is not affected by the markers, because its folds train on sources that do not carry them. These runs were looked at many times before (multiplicity), so we treat them as descriptive.

## 6. Experiment 2: frozen-model interventions and the six-state grid (Logs 40 and 45)

**Declared:** no retraining. A model trained on original pages is scored on changed inputs, with the pass-1 trafilatura and Readability.js outputs as side inputs in every cell.

Six states of WebMainBench-545 (wrappers present or not, class marker on no element, on surviving elements, on wrapper elements, or on both). Word F1, original-trained model and clean-trained model:

| State | Original-trained | Clean-trained |
|---|---|---|
| No wrappers, no class marker (N0) | 0.8832 | 0.8894 |
| No wrappers, marker on surviving elements (N1) | 0.8940 | 0.8889 |
| Wrappers, no marker (P0W0) | 0.8377 | 0.8882 |
| Wrappers, marker on surviving elements only | 0.8512 | 0.8878 |
| Wrappers, marker on wrapper elements only | 0.9001 | 0.8881 |
| Wrappers, marker on both (P1W1, original pages) | 0.9102 | 0.8876 |

The clean-trained model is flat across all six cells (0.8876 to 0.8894).

**What the grid does and does not show.** An earlier two-by-two grid (Log 42) mixed two things: the wrapper tags and the class markers that sit on them. Of 103,675 elements with the class token `mark-selected`, 29,718 (28.7%) are `marked-text` or `marked-tail` wrappers, and 429 of 545 pages have at least one such wrapper. The marker-only state therefore carries a weaker label than the original pages. The text under the class token alone scores word F1 0.9621 against the reference when wrapper-bound markers count and 0.7563 when only markers on surviving elements count. We withdrew the reading that markers and wrappers must appear together in training. The grid shows that preprocessing recipes differ. It does not show a conditional rule.

Feature interventions on the original-trained model (set the unknown-tag column to `div`, restore the two class-hash columns) recover part of the loss. These are statements about this model's features, not about the benchmark.

## 7. Experiment 3: training contamination and marker dependence (Amendment 28)

**Declared before any run** (and unchanged after):

- Three replicates r = 1, 2, 3. Page sampling seed r, lexical model seed 10 + r, tree seed 20 + r (inert: this configuration uses no randomness), contamination assignment by rank of the crc32 of page id, text `dose` and 30 + r. Within a replicate all conditions use the same sampled pages, and contamination is nested (the 25% set is inside the 50% set).
- Contaminated share of WebMainBench training pages (original HTML, the rest fully cleaned): 0%, 25%, 50%, 100%. Native encoding of the wrapper tag as an unknown tag.
- Encoding experiment on 100% contaminated, pass-1 and 0% models: wrapper encoded as `div`, as a dedicated flag (`ded`), or as a random known tag (`rand`). 14 models per replicate, 42 in total.
- Evaluation on WebMainBench-545 in six cells. Synthetic transfer: two further sets, not part of this release, were scored with every text node wrapped in a made-up tag. Their per-page scores are not released and nothing below depends on them.
- Derived quantity Wb = P1W1 minus P1W0, the wrapper-bound marker signal.
- **Pipeline control before any replicate was scored.** Replicate 0 (old settings, 100%) must reproduce P1W1 0.9102, P0W0 0.8377 (tolerance 0.0005), N0 0.8832, N1 0.8940, and the same control on the two transfer sets (tolerance 0.003). It did.
- **Decision rules.** R1 and R2 were rules on the two transfer sets (a drop at 100% and no change at 0%). R3: Wb at least +0.03 at 100% and within 0.005 at 0%. "Replicates" means all three hold in all three replicates. Structure test on the transfer-set drop at 100%: structure-driven if both `div` and `rand` are at most half of the native value, annotation-driven if both are at least 75%, otherwise mixed.

**Results** (means over replicates; the table in the README):

| Contaminated share | 0% | 25% | 50% | 100% |
|---|---|---|---|---|
| Wb on WebMainBench-545 | -0.0002 | +0.0245 | +0.0464 | +0.0677 |

R3 holds in all three replicates (Wb at 100% is +0.059, +0.079 and +0.065), and so did R1 and R2 on the transfer sets. The size is not identical across replicates. The released tables let you check R3 only.

Structure test, run on the transfer-set drop (not in the released tables): `div` is 0.65 and `rand` is 0.33 of the native effect, and `ded` is 1.86. Neither rule holds. The result is **mixed**. Changing the encoding changes the size of the harm a lot but does not remove it. The `div` and `rand` encodings still leave the wrapper's effect on depth and sibling structure in the features, so the runs cannot separate tag identity from wrapper presence.

**Marker-removed control.** On one transfer set, no pass-1 or 0% model shows a drop of 0.02 or more in any replicate. Clean-trained models are not harmed. On WebMainBench-545 the 0% models show Wb of -0.0002.

## 8. Other analyses that are not part of the headline

- **Marker-only reference F1** (`scripts/marker_only_f1.py`): 0.9621, no model involved.
- **Marker audit of eight older sources.** One source (Google Trends 2017) carries a label attribute on every page. Our features cannot read it, so its scores are not inflated. The other seven show no label channel. The check only finds channels on elements present on at least 15% of pages.
- **Natural pages.** The gain of clean-trained over marker-trained models on natural held-out pages (+0.010) sits in two sources (dragnet +0.021, wcxb +0.015). The other seven give +0.001. The synthetic wrapper result must not be used to explain it.
- **Dripper sensitivity** (150 cleaned pages, every text node wrapped): Dripper alone 0.8403 to 0.7911; with the fallback 0.9021 to 0.9090. The loss comes from pages where it selects nothing, and it has a different form from the tree model's.
- **Answer retention on WebSRC** (dev split, 913 pages) was a side test of evidence loss. It is not used here.

## 9. What was decided after seeing data

- Pass 2 (all artifacts) was added after an outside reviewer pointed out the wrapper tags and the style block. Pass 1 stays as the control.
- A reporting bug (NaN in one summary) and a Dripper fallback pairing error were found and fixed before the numbers in this repository were fixed. Raw per-page scores were intact.
- The two-by-two reading of Log 42 was withdrawn after Log 45 (section 6).
- Amendment 28 was scoped to a bounded replication after those corrections. A neural architecture test was not run.

## 10. Limits

1. One model family. The gates we set ourselves (three families, a tested mitigation) were not met.
2. One benchmark. The transfer results are not part of this release, so the released tables show the effect on WebMainBench-545 only.
3. The effect size differs between replicates (Wb at 100%: +0.059 to +0.079).
4. Tag identity is not shown as the mechanism.
5. The official evaluator was not run. No published score is shown to depend on the markers.
6. Natural-page degradation from wrappers was not tested.
7. Intervals are bootstraps over hosts or pages and treat the three replicates only through the rules above. Many looks at the older sources mean that p-values and intervals there are optimistic.
8. Host-level overlap between evaluation and training pages exists ([TRAIN_EVAL_OVERLAP.md](TRAIN_EVAL_OVERLAP.md)).
9. The Dripper training data are unknown to us.
10. Retraining is not packaged ([REPRODUCE_FROM_SCRATCH.md](REPRODUCE_FROM_SCRATCH.md)).
