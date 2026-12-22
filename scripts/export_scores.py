"""Producer script: exports per-page scores from our own local run outputs (out/ folder) to CSV, with pseudonymous identifiers.
It needs the original project layout and a secret key file, and is documented for transparency. Readers of the release use results/*.csv and verify_headline.py instead.
Run from the project root: .venv/bin/python -I -B release/scripts/export_scores.py KEY_FILE
KEY_FILE holds a secret key as hexadecimal text (for example 64 hex characters). The key and the mapping from original to pseudonymous identifiers are never published.
Reads only our own pickles and json files (written by our scripts). No network. Writes release/results/*.csv and *.csv.gz
Identifiers: page 'pg_' + first 12 hex characters of HMAC-SHA256(key, 'page:' + original id); host 'h_' + first 10 of HMAC-SHA256(key, 'host:' + host).
Rows are written ordered by condition and then pseudonym, so row order carries no information about the original order."""
import csv, glob, gzip, hashlib, hmac, io, json, os, pickle, re, sys
from collections import Counter
OUT = 'out'; DST = 'release/results'
KEY = bytes.fromhex(open(sys.argv[1]).read().strip())
def _ps(kind, v, n): return hmac.new(KEY, (kind + ':' + v).encode(), hashlib.sha256).hexdigest()[:n]
def pg(v): return 'pg_' + _ps('page', v, 12)
def ho(v): return 'h_' + _ps('host', v, 10)
def tokenize(t): return re.findall(r'\w+', t.lower()) if t else []
def word_f1(pred, ref):
    p, r = Counter(tokenize(pred)), Counter(tokenize(ref)); pn, rn = sum(p.values()), sum(r.values())
    if not rn: return 1.0 if not pn else 0.0
    if not pn: return 0.0
    o = sum((p & r).values()); pr, rc = o / pn, o / rn
    return 2 * pr * rc / (pr + rc) if pr + rc else 0.0
def J(f): return json.load(open(os.path.join(OUT, f)))
def dtext(v, thr=0.5):
    if v.get('P') is None: return ''
    return '\n'.join(v['texts'].get(i, '') for i, p in zip(v['ids'], v['P']) if p >= thr)
# 1. WebMainBench-545: final model, trafilatura, Readability.js, Dripper+fallback; original / pass 1 / fully cleaned HTML
meta = J('meta_wmb.json'); sc = J('s3c_wmb545.json'); s1 = J('s3s_wmb545.json'); so = J('s3_wmb545.json')
b = J('b_wmb.json'); js = J('js_wmb.json'); bo = J('leak_orig/b_wmb.json')
Dc = pickle.load(open(OUT + '/drof_wmb545.pkl', 'rb')); D1 = pickle.load(open(OUT + '/strip1/drof_wmb545.pkl', 'rb')); D0 = pickle.load(open(OUT + '/leak_orig/drof_wmb545.pkl', 'rb'))
ids = [i for i in meta if i in sc and i in s1 and i in so]
cols = ['final_orig', 'final_p1', 'final_clean', 'traf_orig', 'traf_clean', 'js_clean', 'drip_orig_fb', 'drip_p1_fb', 'drip_clean_fb']
rows = []
for i in ids:
    r = meta[i]['ref']
    vals = [word_f1(so.get(i, ''), r), word_f1(s1.get(i, ''), r), word_f1(sc.get(i, ''), r), word_f1(bo['trafilatura'].get(i, ''), r), word_f1(b['trafilatura'].get(i, ''), r), word_f1(js.get(i, ''), r)]
    for DD in (D0, D1, Dc):
        t = dtext(DD[i]) if i in DD and dtext(DD[i]).strip() else b['trafilatura'].get(i, '')
        vals.append(word_f1(t, r))
    rows.append([pg(i), ho(meta[i]['host'])] + ['%.6f' % v for v in vals])
rows.sort()
with open(DST + '/wmb545_per_page.csv', 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(['page_id', 'host'] + cols); w.writerows(rows)
print('wmb545 rows', len(ids))
# 2. Amendment 28: per-page word F1 for every WebMainBench-545 cell, 14 configurations x 3 replicates (+ replicate 0 control)
dose = []
for fn in sorted(glob.glob(OUT + '/s28/res_*.pkl')):
    m = re.match(r'res_(\d+)_(c\d+|p1)_(\w+)\.pkl', os.path.basename(fn))
    rep, train, enc = m.groups(); pct = 'cleaned_wrappers_kept' if train == 'p1' else train[1:]
    d = pickle.load(open(fn, 'rb'))
    for cond, pages in d.items():
        if not cond.startswith(('P', 'N')): continue   # only the six WebMainBench-545 cells are released
        for pid, v in pages.items(): dose.append((rep, pct, enc, cond, pg(pid), '%.6f' % v))
dose.sort()
with open(DST + '/dose_response_per_page.csv.gz', 'wb') as raw:
    with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0, compresslevel=9) as gz:
        t = io.TextIOWrapper(gz, newline='', encoding='utf-8'); w = csv.writer(t, lineterminator='\n')
        w.writerow(['replicate', 'contaminated_pct', 'encoding', 'condition', 'page_id', 'word_f1']); w.writerows(dose); t.flush(); t.detach()
print('dose-response rows', len(dose))
