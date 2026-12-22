"""Count annotation-tool markers in the html field of a WebMainBench-style JSONL file. Standard library only.
Usage: python -I -B scripts/audit_markers.py path/to/file.jsonl [--field html]
Read-only. Prints, per pattern, the number of pages that contain it and the total occurrences, plus the share of class-marked elements that are wrapper tags.
A count shows that markers are present. It does not show that any model or score depends on them."""
import argparse, json, re
PATTERNS = [
    ('cc-select="true"', r'cc-select\s*=\s*["\']?true'),
    ('data-anno-uid', r'data-anno-uid'),
    ('class token mark-selected', r'class\s*=\s*["\'][^"\']*\bmark-selected\b'),
    ('<marked-text', r'<marked-text\b'),
    ('<marked-tail', r'<marked-tail\b'),
    ('<marked-inline', r'<marked-inline\b'),
    ('style block cc-extraStyle', r'cc-extraStyle'),
    ('string immersive-translate (first look)', r'immersive[-_ ]?translate'),
]
WRAP_MARKED = re.compile(r'<marked-(?:text|tail)\b[^>]*class\s*=\s*["\'][^"\']*\bmark-selected\b', re.I)
CLASS_MARKED = re.compile(r'class\s*=\s*["\'][^"\']*\bmark-selected\b', re.I)
ap = argparse.ArgumentParser(); ap.add_argument('path'); ap.add_argument('--field', default='html'); a = ap.parse_args()
with open(a.path, encoding='utf-8') as f: pages = [(json.loads(l).get(a.field) or '') for l in f]
print('pages', len(pages))
print('%-42s %6s %12s' % ('pattern', 'pages', 'occurrences'))
for name, rx in PATTERNS:
    c = re.compile(rx, re.I); n = [len(c.findall(h)) for h in pages]
    print('%-42s %6d %12d' % (name, sum(1 for x in n if x), sum(n)))
tot = sum(len(CLASS_MARKED.findall(h)) for h in pages); wr = sum(len(WRAP_MARKED.findall(h)) for h in pages)
print('class-marked elements %d, of which marked-text or marked-tail wrappers %d' % (tot, wr))
