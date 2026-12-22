"""Marker-only extraction F1: how much of the reference text can be read straight from the annotation markers, with no model.
Usage: python -I -B scripts/marker_only_f1.py path/to/WebMainBench_545.jsonl [--ref-field groundtruth_content]
Needs lxml. Read-only. For every page: take the outermost elements whose class has the token mark-selected, concatenate their text, and score word F1 against the reference text.
Two variants, as defined in the project log (Log 45):
  all markers    : every element carrying the class token (wrapper tags marked-text / marked-tail included)
  surviving only : the same, but without the wrapper tags, i.e. what remains if wrappers are removed first
Also reports the same for the attribute cc-select="true" (outermost elements).
Word F1 uses the tokens \\w+ lowercased and bag-of-words overlap. The reference has Markdown images and links reduced to their text and code-fence lines dropped (as in our evaluation).
The published numbers on the 545-page subset are 0.9621 (all markers) and 0.7563 (surviving only). A high value shows the markers carry the answer. It does not show that any model uses them."""
import argparse, json, re
from collections import Counter
from lxml import html
def tokenize(t): return re.findall(r'\w+', t.lower()) if t else []
def f1(pred, ref):
    p, r = Counter(tokenize(pred)), Counter(tokenize(ref)); pn, rn = sum(p.values()), sum(r.values())
    if not rn: return 1.0 if not pn else 0.0
    if not pn: return 0.0
    o = sum((p & r).values()); pr, rc = o / pn, o / rn
    return 2 * pr * rc / (pr + rc) if pr + rc else 0.0
def clean_md(s):
    s = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', s or ''); s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s)
    return '\n'.join(l for l in s.split('\n') if not l.strip().startswith('```'))
def outer_text(root, nodes):
    return ' '.join(e.text_content() for e in root.iter() if e in nodes and nodes.isdisjoint(e.iterancestors()))
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('path'); ap.add_argument('--ref-field', default='groundtruth_content'); a = ap.parse_args(argv)
    rows = {k: [] for k in ('all_class', 'surviving_class', 'cc_select')}; n = skipped = 0
    with open(a.path, encoding='utf-8') as f: lines = f.readlines()
    for l in lines:
        r = json.loads(l); ref = clean_md(r.get(a.ref_field) or '')
        if not ref.strip(): skipped += 1; continue
        root = html.fromstring(r['html']); n += 1
        sel = {e for e in root.iter() if isinstance(e.tag, str) and 'mark-selected' in (e.get('class') or '').split()}
        wrap = {e for e in sel if e.tag in ('marked-tail', 'marked-text')}
        ccs = {e for e in root.iter() if isinstance(e.tag, str) and e.get('cc-select') == 'true'}
        rows['all_class'].append(f1(outer_text(root, sel), ref)); rows['surviving_class'].append(f1(outer_text(root, sel - wrap), ref)); rows['cc_select'].append(f1(outer_text(root, ccs), ref))
    print('pages scored %d (skipped %d without reference text in field %s)' % (n, skipped, a.ref_field))
    for k, label in (('all_class', 'class mark-selected, all markers (wrappers included)'), ('surviving_class', 'class mark-selected, surviving elements only'), ('cc_select', 'attribute cc-select="true"')):
        print('%-58s mean word F1 %.4f' % (label, sum(rows[k]) / max(1, len(rows[k]))))
    return rows
if __name__ == '__main__': main()
