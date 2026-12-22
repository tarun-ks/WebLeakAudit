# Follow-up research tasks (scoped, not started)

None of these was run for version 1. Each needs its own approval, because each needs a download, an install, or training.

## E-A: the official evaluator with the residual markers
Question: does the current official WebMainBench evaluation, with its default annotation cleaning on, change its scores when the residual `cc-select`, class `mark-selected` and `cc-extraStyle` are removed?
Design: run the official evaluator on the 545 pages with a rule-based extractor (trafilatura) on three inputs: as released, residual markers removed, wrappers removed. Needs cloning or installing the official evaluator (not approved).
Prediction from our own logs: little or no change for rule-based extractors (trafilatura did not move when attributes and classes were removed). A null result is informative for the claim "published rule-based scores are not affected". It says nothing about learned extractors.

## E-B: Dripper alone
Score Dripper without trafilatura fallback on original, pass-1 and fully cleaned pages. Our current numbers (0.9056 to 0.9010) use the fallback. Needs GPU or long CPU time and the MinerU-HTML model.

## E-C: a second model family
Repeat the dose-response design with a model that is not a histogram gradient boosting model on hashed words, for example a linear model on class and tag features, or a small sequence model. Needed before any wording about learned extractors in general. Needs training (not approved).

## E-D: natural-page degradation
We tested synthetic wrapping only. Whether markers hurt on natural pages from other sources is untested.

## Rule for all four
Declare the protocol and decision rules before the run, log the result once, and report negative results.
