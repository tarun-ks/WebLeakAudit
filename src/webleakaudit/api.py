"""Public Python API."""
import json
from functools import partial

from . import cleaning as _clean
from . import scanning as _scan
from .cleaning import clean_html
from .dataio import read_pages, InputError
from .discover import analyse, Policy, _parse, _features, _text
from .signatures import BY_ID
from .text import strip_markdown, bag


def scan(path, html_field='html', url_field=None, host_field=None, max_pages=0, seed=0):
    """Count known annotation artifacts and plugin residue. Returns a dict (see schema_version)."""
    return _scan.scan(path, html_field, url_field, host_field, max_pages, seed)


def clean(src, dst, html_field='html', artifacts=None, verify_text=False, force=False):
    """Write a new file without the documented removable artifacts. Returns a summary dict."""
    return _clean.clean_file(src, dst, html_field, artifacts, verify_text, force)


def _factory(path, html_field, reference_field, url_field, host_field, max_pages, seed, markdown, id_field):
    ref_fn = strip_markdown if markdown else None
    return partial(read_pages, path, html_field=html_field, reference_field=reference_field, url_field=url_field,
                   host_field=host_field, limit=max_pages, seed=seed, reference_fn=ref_fn, id_field=id_field)


def _usable(factory):
    """Yield (position, page) for pages that analyse() will score, in the same order."""
    pos = 0
    for p in factory():
        if not (p['reference'] or '').strip():
            continue
        if _parse(p['html']) is None:
            continue
        yield pos, p
        pos += 1


def _add_examples(res, factory, per_feature=3, max_features=6):
    targets = [r for r in res['features'] if r['classification'] in ('known', 'review')][:max_features]
    want = {}
    f1_all = res['_f1_all']
    for r in targets:
        rows = sorted(r['_rows'], key=lambda x: x[1])
        mid = rows[len(rows) // 2][1] if rows else 0
        pick = sorted(rows, key=lambda x: (abs(x[1] - mid), x[0]))[:per_feature]
        r['examples'] = []
        for pi, f1, _, _ in pick:
            want.setdefault(pi, []).append((r, f1))
    if not want:
        return
    for pos, p in _usable(factory):
        if pos not in want:
            continue
        root = _parse(p['html'])
        for r, f1 in want[pos]:
            es = [e for e in root.iter() if isinstance(e.tag, str) and r['feature'] in _features(e)]
            s = set(es)
            top = [e for e in es if not any(a in s for a in e.iterancestors())]
            if not top:
                continue
            from lxml import html as LH
            r['examples'].append(dict(page=p['id'], host=p['host'], f1=round(f1, 4), whole_page_f1=round(f1_all[pos], 4),
                                      reference=(p['reference'] or '')[:300],
                                      recovered=' '.join(' '.join(_text(e).split()) for e in top)[:300],
                                      markup=LH.tostring(top[0], encoding='unicode')[:500]))
        if pos >= max(want):
            break


def _public(res):
    from . import __version__
    res['version'] = __version__
    for k in [k for k in res if k.startswith('_')]:
        del res[k]
    for r in res['features']:
        r.pop('_rows', None)
    return res


def discover(path, reference_field, html_field='html', url_field=None, host_field=None, max_pages=200, seed=0,
             markdown_reference=False, id_field=None, policy=None, examples=True, compare_cleaned=True, progress=None):
    """Find features that recover the reference text and classify them. See docs/HOW_IT_WORKS.md."""
    policy = policy or Policy()
    fac = _factory(path, html_field, reference_field, url_field, host_field, max_pages, seed, markdown_reference, id_field)
    res = analyse(fac, policy, progress)
    res.update(fields=dict(html=html_field, reference=reference_field, url=url_field, host=host_field), sample=dict(max_pages=max_pages, seed=seed))
    if examples:
        _add_examples(res, fac)
    known = [r for r in res['features'] if r['classification'] == 'known' and any(BY_ID[i].removable for i in r['signature_ids'])]
    if compare_cleaned and known:
        after = analyse(fac, policy, None, html_map=clean_html)
        res['after_cleaning'] = dict(
            pages=after['pages'], whole_page_f1=after['whole_page_f1'],
            known_remaining=[r['label'] for r in after['features'] if r['classification'] == 'known'],
            review=[dict(label=r['label'], f1=r['f1'], coverage=r['coverage']) for r in after['features'] if r['classification'] == 'review'],
            best_remaining=[dict(label=r['label'], f1=r['f1'], coverage=r['coverage'], classification=r['classification'])
                            for r in after['features'] if r['classification'] in ('common_high', 'common')][:5])
    return _public(res)


def write_report(result, path, include_examples=True, protect=(), force=False):
    """Write the HTML report to a new file. Never replaces a file in `protect` (pass the dataset path),
    and replaces any other existing file only with force=True. The file appears only when complete."""
    from .report import render
    from .safeio import write_text
    write_text(path, render(result, include_examples), protect, force, '--report')


def write_json(result, path, protect=(), force=False):
    """Write the result as JSON, with the same protections as write_report."""
    from .safeio import write_text
    write_text(path, json.dumps(result, ensure_ascii=False, indent=1), protect, force, '--json')
