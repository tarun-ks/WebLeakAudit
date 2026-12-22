"""Audit browser-plugin elements (Immersive Translate and other injected custom markup) in the html field of a WebMainBench-style JSONL file.
Usage: python -I -B scripts/audit_plugin_elements.py path/to/file.jsonl [--field html] [--limit N]
Needs lxml. Read-only. Parses the HTML as data; nothing is rendered or executed.
Reports: (1) where the string 'immersive-translate' occurs (tag name, attribute name, attribute value, class token, text, style or script); (2) how many plugin elements sit inside annotated (cc-select="true") subtrees,
i.e. inside the ground-truth region; (3) the most common custom tags and data-* attribute names by page coverage, to show other injected markup. Example elements (with attribute values) are printed only with --examples."""
import argparse, json, re, collections
from lxml import html
ap = argparse.ArgumentParser(); ap.add_argument('path'); ap.add_argument('--field', default='html'); ap.add_argument('--limit', type=int, default=0); ap.add_argument('--examples', action='store_true', help='also print example elements with attribute values (may contain third-party markup; not used for the released audit file)'); a = ap.parse_args()
IT = re.compile(r'immersive[-_ ]?translate', re.I)
where = collections.Counter(); pages_where = collections.defaultdict(set)
pages = n = 0; pages_plugin = pages_in_main = 0; elems_plugin = elems_in_main = 0
custom_tag = collections.defaultdict(set); data_attr = collections.defaultdict(set); other_tr = collections.defaultdict(set)
ex = []
with open(a.path, encoding='utf-8') as _f: _lines = _f.readlines()
for idx, l in enumerate(_lines):
    if a.limit and idx >= a.limit: break
    h = json.loads(l).get(a.field) or ''; pages += 1
    try: root = html.fromstring(h)
    except Exception: continue
    plug = in_main = 0
    for e in root.iter():
        if not isinstance(e.tag, str): continue
        tag = e.tag.lower(); hit = False
        if '-' in tag and not tag.startswith(('marked-',)) : custom_tag[tag].add(idx)
        for k, v in e.attrib.items():
            if k.lower().startswith('data-'): data_attr[k.lower()].add(idx)
            if IT.search(k): where['attribute name'] += 1; pages_where['attribute name'].add(idx); hit = True
            elif k.lower() == 'class':
                if any(IT.search(t) for t in v.split()): where['class token'] += 1; pages_where['class token'].add(idx); hit = True
            elif IT.search(v or ''): where['attribute value'] += 1; pages_where['attribute value'].add(idx); hit = True
        if IT.search(tag): where['tag name'] += 1; pages_where['tag name'].add(idx); hit = True
        if tag in ('style', 'script') and IT.search(e.text or ''): where[tag + ' text'] += 1; pages_where[tag + ' text'].add(idx)
        if hit:
            plug += 1
            if e.xpath('ancestor-or-self::*[@cc-select="true"]'): in_main += 1
            if len(ex) < 6: ex.append((idx, e.tag, dict(list(e.attrib.items())[:3]), (e.text or '')[:50]))
        for k in e.attrib:
            if re.search(r'translat', k, re.I) and not IT.search(k): other_tr[k.lower()].add(idx)
    elems_plugin += plug; elems_in_main += in_main; pages_plugin += plug > 0; pages_in_main += in_main > 0
print('pages', pages)
print('pages with a plugin element (tag, attribute, class or value match): %d (%.1f%%); elements %d' % (pages_plugin, 100 * pages_plugin / pages, elems_plugin))
print('pages with a plugin element inside an annotated cc-select subtree: %d; such elements %d' % (pages_in_main, elems_in_main))
print('match locations (occurrences, pages):'); [print('   %-18s %7d %6d' % (k, v, len(pages_where[k]))) for k, v in where.most_common()]
if a.examples: print('examples (page index, tag, first attributes, text start):'); [print('  ', x) for x in ex]
print('other attributes with "translat" in the name (pages):', {k: len(v) for k, v in sorted(other_tr.items(), key=lambda kv: -len(kv[1]))[:8]})
print('custom tags other than marked-*, by pages:', [(k, len(v)) for k, v in sorted(custom_tag.items(), key=lambda kv: -len(kv[1]))[:12]])
print('data-* attributes by pages:', [(k, len(v)) for k, v in sorted(data_attr.items(), key=lambda kv: -len(kv[1]))[:12]])
