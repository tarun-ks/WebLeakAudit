"""Word-level F1 between two texts. Lowercase, split on \\w+, bag-of-words overlap (the metric used in the release tables)."""
import re
from collections import Counter

_TOKEN = re.compile(r'\w+')
_MD_IMAGE = re.compile(r'!\[[^\]]*\]\([^)]*\)')
_MD_LINK = re.compile(r'\[([^\]]*)\]\([^)]*\)')


def tokens(text):
    return _TOKEN.findall(text.lower()) if text else []


def bag(text):
    return Counter(tokens(text))


def f1_bags(pred, ref):
    """F1 of two Counters. Empty reference: 1.0 only if the prediction is empty too."""
    pn, rn = sum(pred.values()), sum(ref.values())
    if not rn:
        return 1.0 if not pn else 0.0
    if not pn:
        return 0.0
    overlap = sum((pred & ref).values())
    if not overlap:
        return 0.0
    p, r = overlap / pn, overlap / rn
    return 2 * p * r / (p + r)


def word_f1(pred, ref):
    return f1_bags(bag(pred), bag(ref))


def strip_markdown(text):
    """Drop image and link targets and fenced-code lines, keep link text. For references stored as Markdown."""
    text = _MD_LINK.sub(r'\1', _MD_IMAGE.sub(' ', text or ''))
    return '\n'.join(line for line in text.split('\n') if not line.strip().startswith('```'))
