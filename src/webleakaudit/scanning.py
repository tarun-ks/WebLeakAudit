"""Mode A: find known annotation artifacts. Needs no reference answers."""
import time
from collections import defaultdict

from .dataio import read_pages
from .signatures import SIGNATURES


def scan(path, html_field='html', url_field=None, host_field=None, limit=0, seed=0):
    t0 = time.time()
    pages = 0
    hits = {s.id: dict(pages=0, occurrences=0, hosts=set()) for s in SIGNATURES}
    hosts = set()
    for p in read_pages(path, html_field=html_field, url_field=url_field, host_field=host_field, limit=limit, seed=seed):
        pages += 1
        if p['host']:
            hosts.add(p['host'])
        for s in SIGNATURES:
            n = sum(1 for _ in s.detect.finditer(p['html']))
            if n:
                h = hits[s.id]
                h['pages'] += 1
                h['occurrences'] += n
                if p['host']:
                    h['hosts'].add(p['host'])
    rows = []
    for s in SIGNATURES:
        h = hits[s.id]
        rows.append(dict(id=s.id, label=s.label, kind=s.kind, source=s.source, explanation=s.explanation, removable=s.removable,
                         pages=h['pages'], coverage=h['pages'] / pages if pages else 0.0, occurrences=h['occurrences'], hosts=len(h['hosts'])))
    return dict(schema_version=1, mode='scan', pages=pages, hosts=len(hosts), seconds=round(time.time() - t0, 2), signatures=rows)


def verdict(result, min_share=0.01):
    found = [r for r in result['signatures'] if r['kind'] == 'annotation' and r['pages'] and r['coverage'] >= min_share]
    return found
