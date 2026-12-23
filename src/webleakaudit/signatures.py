"""Known annotation artifacts and plugin residue. Each entry says how to detect it, how to remove it (if removal is safe) and why.

Only entries with removable=True are ever removed by `webleakaudit clean`. Unknown predictive features are never removed automatically.
"""
import re
from dataclasses import dataclass, field
from typing import Callable, Pattern

_Q = r'''(?:"[^"]*"|'[^']*'|[^\s>"']+)'''   # an attribute value, quoted or not


def attr_re(name):
    return re.compile(r'\s' + re.escape(name) + r'\s*=\s*' + _Q, re.I)


def class_token_re(token):
    t = re.escape(token)
    return re.compile(r'(?:\sclass\s*=\s*)(?:"[^"]*(?<![\w-])' + t + r'(?![\w-])[^"]*"|\'[^\']*(?<![\w-])' + t + r'(?![\w-])[^\']*\')', re.I)


_CLASS_ATTR = re.compile(r'''(\sclass\s*=\s*)(?:"([^"]*)"|'([^']*)')''', re.I)


def strip_attribute(name):
    pat = attr_re(name)
    return lambda h: pat.sub('', h)


def strip_class_token(token):
    tok = re.compile(r'(?<![\w-])' + re.escape(token) + r'(?![\w-])')

    def fix(m):
        v = m.group(2) if m.group(2) is not None else m.group(3)
        if not tok.search(v):
            return m.group(0)
        v = re.sub(r'\s+', ' ', tok.sub('', v)).strip()
        return m.group(1) + '"' + v + '"' if v else ''
    return lambda h: _CLASS_ATTR.sub(fix, h)


def unwrap_tags(names):
    pat = re.compile(r'</?(?:' + '|'.join(map(re.escape, names)) + r')\b[^>]*>', re.I)
    return lambda h: pat.sub('', h)


def remove_style_block(style_id):
    pat = re.compile(r'<style\b[^>]*\bid\s*=\s*["\']?' + re.escape(style_id) + r'["\']?[^>]*>.*?</style>', re.I | re.S)
    return lambda h: pat.sub('', h)


@dataclass
class Signature:
    id: str
    label: str
    kind: str                      # 'annotation' or 'plugin'
    source: str
    explanation: str
    detect: Pattern
    features: Pattern              # matches internal feature names found by `discover`
    removable: bool
    strip: Callable = field(default=lambda h: h)


SIGNATURES = [
    Signature('cc-select', 'attribute cc-select', 'annotation', 'WebMainBench annotation tool',
              'Marks the elements a human annotator selected as main content. It is the label itself.',
              attr_re('cc-select'), re.compile(r'^(attr:cc-select|val:cc-select=.*)$'), True, strip_attribute('cc-select')),
    Signature('mark-selected', 'class token mark-selected', 'annotation', 'WebMainBench annotation tool',
              'Class added to the same selected elements as cc-select.',
              class_token_re('mark-selected'), re.compile(r'^cls:mark-selected$'), True, strip_class_token('mark-selected')),
    Signature('data-anno-uid', 'attribute data-anno-uid', 'annotation', 'WebMainBench annotation tool',
              'Per-element identifier written by the annotation tool. It sits on every element, so it does not recover the text by itself. It shows that the page went through the tool.',
              attr_re('data-anno-uid'), re.compile(r'^attr:data-anno-uid$'), True, strip_attribute('data-anno-uid')),
    Signature('marked-wrappers', 'tags marked-text, marked-tail, marked-inline', 'annotation', 'WebMainBench annotation tool',
              'Wrapper tags the annotation tool put around text nodes. On their own they cover only part of the labelled text, but their position follows the labelled region.',
              re.compile(r'<marked-(?:text|tail|inline)\b', re.I), re.compile(r'^tag:marked-(text|tail|inline)$'), True,
              unwrap_tags(['marked-text', 'marked-tail', 'marked-inline'])),
    Signature('cc-extraStyle', 'style block cc-extraStyle', 'annotation', 'WebMainBench annotation tool',
              'Style element injected by the annotation tool to highlight selections. Does not change visible text.',
              re.compile(r'<style\b[^>]*\bid\s*=\s*["\']?cc-extraStyle', re.I), re.compile(r'^$'), True, remove_style_block('cc-extraStyle')),
    Signature('__label', 'attribute __label', 'annotation', 'Google-Trends-2017 dataset (2023 combined archive)',
              'Attribute whose value names the role of the element (main, author, date, title, comment, caption). It is the label itself.',
              attr_re('__label'), re.compile(r'^(attr:__label|val:__label=.*)$'), True, strip_attribute('__label')),
    Signature('immersive-translate', 'Immersive Translate plugin markup', 'plugin', 'browser translation plugin',
              'Elements injected by a translation plugin while the page was saved. Not a label leak. It adds text and elements, so `clean` leaves it in place.',
              re.compile(r'immersive[-_ ]?translate', re.I), re.compile(r'immersive[-_]?translate', re.I), False),
]

BY_ID = {s.id: s for s in SIGNATURES}


def known_for_feature(name):
    """Signature id for an internal feature name such as 'cls:mark-selected', or None."""
    for s in SIGNATURES:
        if s.features.search(name):
            return s.id
    return None
