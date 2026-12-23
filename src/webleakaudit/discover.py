"""Mode B: discover HTML features that recover the reference text, and sort them into known artifacts, review candidates and ordinary content.

A high F1 on its own never means leakage. Many ordinary features (article, entry-content, main) recover the answer well on the pages that have them.
What separates a leak candidate from ordinary markup, in this tool, is that the feature
  1. is present on most pages (coverage),
  2. recovers the reference much better than the whole page text does (lift),
  3. does so on many unrelated hosts, not on one site family (hosts, host agreement), and
  4. keeps doing so on hosts that were not used to pick it (validation split).
Unknown features that pass are labelled "review recommended". Only features with a documented signature are ever called artifacts.
"""
import hashlib
import re
import resource
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict

from .dataio import read_pages, InputError
from .signatures import known_for_feature, BY_ID
from .text import bag, f1_bags

SCHEMA_VERSION = 1


@dataclass
class Policy:
    min_coverage: float = 0.5          # share of pages where the feature is present (and recovers some text)
    min_f1: float = 0.90               # mean F1 on those pages
    min_lift: float = 0.15             # mean (feature F1 minus whole-page F1) on those pages
    min_hosts: int = 5                 # distinct hosts
    min_host_agreement: float = 0.80   # share of hosts whose mean F1 is at least min_f1
    validate_min_coverage: float = 0.40
    validate_min_f1: float = 0.85
    validate_min_lift: float = 0.10
    candidate_coverage: float = 0.10   # features rarer than this are not scored
    max_candidates: int = 1500


_CONTROL = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f]')


def _parse(html):
    from lxml import html as LH
    html = _CONTROL.sub('', html)
    try:
        root = LH.fromstring(html.encode('utf-8', 'replace'), parser=LH.HTMLParser(encoding='utf-8', remove_comments=True, remove_pis=True))
    except Exception:
        return None
    for s in root.xpath('//script|//style|//noscript'):
        s.drop_tree()
    return root


def _features(e):
    f = ['tag:' + e.tag]
    for k, v in e.attrib.items():
        k = k.lower()
        f.append('attr:' + k)
        if k == 'class':
            f += ['cls:' + c for c in v.split()[:20]]
        elif len(v) <= 24:
            f.append('val:%s=%s' % (k, v.strip().lower()))
    return f


def feature_label(name):
    kind, _, rest = name.partition(':')
    return {'tag': '<%s>' % rest, 'attr': 'attribute ' + rest, 'cls': 'class ' + rest, 'val': 'attribute value ' + rest}.get(kind, name)


def _text(e):
    return ' '.join(e.itertext())


def _page_scores(root, ref_bag, cand):
    by = defaultdict(list)
    for e in root.iter():
        if not isinstance(e.tag, str):
            continue
        for f in _features(e):
            if f in cand:
                by[f].append(e)
    out = {}
    for f, es in by.items():
        s = set(es)
        top = [e for e in es if not any(a in s for a in e.iterancestors())]
        t = '\n'.join(_text(e) for e in top)
        if not t.strip():
            continue
        b = bag(t)
        h = hashlib.md5(' '.join(sorted(b.elements())).encode()).hexdigest()[:12]
        out[f] = (f1_bags(b, ref_bag), len(top), h)
    body = root.find('.//body')
    whole = f1_bags(bag(_text(body if body is not None else root)), ref_bag)
    return out, whole


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def _split_key(host_or_page):
    return int(hashlib.md5(host_or_page.encode()).hexdigest(), 16) % 2


def _stats(rows, subset, hostkey, f1_all, min_f1):
    sel = [r for r in rows if r[0] in subset]
    n = len(sel)
    if not n:
        return dict(pages=0, coverage=0.0, f1=0.0, whole_f1=0.0, lift=0.0, hosts=0, host_agreement=0.0)
    by_host = defaultdict(list)
    for pi, f1, _, _ in sel:
        by_host[hostkey[pi]].append(f1)
    hm = [_mean(v) for v in by_host.values()]
    return dict(pages=n, coverage=n / len(subset), f1=_mean(r[1] for r in sel), whole_f1=sum(r[1] for r in sel) / len(subset),
                lift=_mean(r[1] - f1_all[r[0]] for r in sel), hosts=len(by_host),
                host_agreement=sum(1 for m in hm if m >= min_f1) / len(hm))


def _group(feats, rows):
    """Union features that recover the same text on (almost) the same pages."""
    parent = {f: f for f in feats}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    pagesets = {f: {r[0]: r[3] for r in rows[f]} for f in feats}
    order = sorted(feats, key=lambda f: len(pagesets[f]))
    for i, a in enumerate(order):
        pa = pagesets[a]
        for b in order[i + 1:]:
            pb = pagesets[b]
            if len(pb) > len(pa) * 1.06 + 1:
                break
            common = pa.keys() & pb.keys()
            if len(common) < 0.95 * max(len(pa), len(pb)):
                continue
            same = sum(1 for k in common if pa[k] == pb[k])
            if same >= 0.95 * len(common):
                parent[find(b)] = find(a)
    groups = defaultdict(list)
    for f in feats:
        groups[find(f)].append(f)
    return list(groups.values())


def _merge_known(rows):
    """One row per documented signature: keep the member that recovers the most, list the others as members."""
    best, drop = {}, set()
    for i, r in enumerate(rows):
        if r['classification'] != 'known':
            continue
        key = tuple(r['signature_ids'])
        if key in best:
            j = best[key]
            keep, other = (j, i) if rows[j]['f1'] >= r['f1'] else (i, j)
            rows[keep]['members'] += [m for m in rows[other]['members'] if m not in rows[keep]['members']]
            drop.add(other)
            best[key] = keep
        else:
            best[key] = i
    return [r for i, r in enumerate(rows) if i not in drop]


def _reasons(st, policy):
    why = []
    if st['coverage'] < policy.min_coverage:
        why.append('present on only %d%% of pages (a leak candidate needs %d%%)' % (round(100 * st['coverage']), round(100 * policy.min_coverage)))
    if st['lift'] < policy.min_lift:
        why.append('only %+.2f F1 better than the whole page (needs %+.2f)' % (st['lift'], policy.min_lift))
    if st['hosts'] < policy.min_hosts:
        why.append('seen on %d host%s (needs %d)' % (st['hosts'], '' if st['hosts'] == 1 else 's', policy.min_hosts))
    elif st['host_agreement'] < policy.min_host_agreement:
        why.append('reaches F1 %.2f on only %d%% of hosts (needs %d%%)' % (policy.min_f1, round(100 * st['host_agreement']), round(100 * policy.min_host_agreement)))
    return why


def _peak_mb():
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(r / (1024 * 1024) if sys.platform == 'darwin' else r / 1024, 1)


def analyse(page_factory, policy=None, progress=None, html_map=None):
    """page_factory() yields page dicts (id, html, reference, host). Returns the full result dict (without examples)."""
    policy = policy or Policy()
    t0 = time.time()
    # pass 1: document frequency of every feature
    df = Counter()
    n_pages = skipped = 0
    for p in page_factory():
        if not (p['reference'] or '').strip():
            skipped += 1
            continue
        root = _parse(html_map(p['html']) if html_map else p['html'])
        if root is None:
            skipped += 1
            continue
        n_pages += 1
        seen = set()
        for e in root.iter():
            if isinstance(e.tag, str):
                seen.update(_features(e))
        df.update(seen)
        if progress:
            progress('reading', n_pages)
    if n_pages < 10:
        raise InputError('only %d usable pages (with a reference and parseable HTML). Need at least 10.' % n_pages)
    cutoff = max(2, int(policy.candidate_coverage * n_pages))
    cand = {f for f, c in df.most_common(policy.max_candidates) if c >= cutoff}
    # pass 2: per-page scores
    rows = defaultdict(list)
    hostkey, f1_all, ids = [], [], []
    pi = 0
    for p in page_factory():
        if not (p['reference'] or '').strip():
            continue
        root = _parse(html_map(p['html']) if html_map else p['html'])
        if root is None:
            continue
        sc, whole = _page_scores(root, bag(p['reference']), cand)
        for f, (f1, ne, h) in sc.items():
            rows[f].append((pi, f1, ne, h))
        hostkey.append(p['host'] or ('page-%d' % pi))
        f1_all.append(whole)
        ids.append(p['id'])
        pi += 1
        if progress:
            progress('scoring', pi)
    hosts_known = any(not h.startswith('page-') for h in hostkey)
    n_hosts = len(set(hostkey))
    split = [_split_key(hostkey[i] if hosts_known else str(i)) for i in range(n_pages)]
    everyone = set(range(n_pages))
    disc = {i for i in everyone if split[i] == 0}
    valid = everyone - disc
    # features worth grouping and listing
    stats = {f: _stats(rows[f], everyone, hostkey, f1_all, policy.min_f1) for f in rows}
    interesting = [f for f in rows if (stats[f]['f1'] >= 0.8 or known_for_feature(f)) and stats[f]['pages'] >= 3]
    groups = _group(interesting, rows)
    out_rows = []
    for members in groups:
        def prio(f):
            return (0 if known_for_feature(f) else 1, -stats[f]['coverage'], f)
        members.sort(key=prio)
        rep = members[0]
        st = stats[rep]
        known_ids = sorted({known_for_feature(f) for f in members if known_for_feature(f)})
        sd = _stats(rows[rep], disc, hostkey, f1_all, policy.min_f1)
        sv = _stats(rows[rep], valid, hostkey, f1_all, policy.min_f1)
        passes = lambda s, cov, f1, lift: s['coverage'] >= cov and s['f1'] >= f1 and s['lift'] >= lift
        leak_like = (passes(st, policy.min_coverage, policy.min_f1, policy.min_lift) and st['hosts'] >= policy.min_hosts
                     and st['host_agreement'] >= policy.min_host_agreement
                     and passes(sv, policy.validate_min_coverage, policy.validate_min_f1, policy.validate_min_lift)
                     and passes(sd, policy.validate_min_coverage, policy.validate_min_f1, policy.validate_min_lift))
        if known_ids:
            cls, why = 'known', ['matches the documented signature: %s' % ', '.join(BY_ID[k].label for k in known_ids)]
        elif leak_like:
            cls, why = 'review', ['present on %d%% of pages and %d hosts, recovers the reference %+.2f F1 better than the whole page, and holds on the held-out hosts (F1 %.2f)'
                                  % (round(100 * st['coverage']), st['hosts'], st['lift'], sv['f1'])]
        elif st['f1'] >= policy.min_f1:
            cls, why = 'common_high', _reasons(st, policy) or ['did not hold on the held-out hosts']
        else:
            cls, why = 'common', []
        out_rows.append(dict(
            feature=rep, label=feature_label(rep), kind=rep.split(':')[0], members=[dict(feature=m, label=feature_label(m)) for m in members],
            classification=cls, why=why, signature_ids=known_ids,
            pages=st['pages'], coverage=round(st['coverage'], 4), f1=round(st['f1'], 4), whole_f1=round(st['whole_f1'], 4),
            lift=round(st['lift'], 4), hosts=st['hosts'], host_agreement=round(st['host_agreement'], 4),
            mean_elements=round(_mean(r[2] for r in rows[rep]), 2),
            discovery=dict(f1=round(sd['f1'], 4), coverage=round(sd['coverage'], 4), lift=round(sd['lift'], 4)),
            validation=dict(f1=round(sv['f1'], 4), coverage=round(sv['coverage'], 4), lift=round(sv['lift'], 4)),
            _rows=rows[rep]))
        if cls in ('known', 'review') and hosts_known:
            bh = defaultdict(list)
            for pi_, f1_, _, _ in rows[rep]:
                bh[hostkey[pi_]].append(f1_)
            ht = sorted(((h, len(v), _mean(v)) for h, v in bh.items()), key=lambda x: (-x[1], x[0]))[:8]
            out_rows[-1]['host_table'] = [dict(host=h, pages=c, f1=round(m, 4)) for h, c, m in ht]
    out_rows = _merge_known(out_rows)
    if not hosts_known:
        for r in out_rows:
            r['hosts'] = r['host_agreement'] = None
    order = {'known': 0, 'review': 1, 'common_high': 2, 'common': 3}
    out_rows.sort(key=lambda r: (order[r['classification']], -r['f1'] * r['coverage'], r['feature']))
    res = dict(schema_version=SCHEMA_VERSION, mode='discover', pages=n_pages, skipped_pages=skipped, hosts=n_hosts if hosts_known else None,
               hosts_known=hosts_known, candidate_features=len(cand), grouped_features=len(groups),
               whole_page_f1=round(_mean(f1_all), 4), policy=asdict(policy),
               seconds=round(time.time() - t0, 2), peak_memory_mb=_peak_mb(), features=out_rows,
               _ids=ids, _hostkey=hostkey, _f1_all=f1_all)
    return res
