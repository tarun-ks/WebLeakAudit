"""Verify the headline numbers from the released per-page score tables only. Needs numpy.
Run from the repository root: python -I -B scripts/verify_headline.py [--results-dir results]
Exit code 0 when every check passes, 1 when any check fails, 2 when an input file is missing or unreadable.
Reads results/wmb545_per_page.csv and results/dose_response_per_page.csv.gz. No other input, no network.
Logged values are the numbers recorded in our private project log (Logs 38 and 46) at 4 decimals; a check passes if the recomputed value is within 0.0006."""
import argparse, csv, gzip, collections, os, sys
import numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('--results-dir', default='results'); ARGS = ap.parse_args()
RD = ARGS.results_dir
TOL = 0.0006
try:
    rows = list(csv.DictReader(open(os.path.join(RD, 'wmb545_per_page.csv'))))
    assert rows
except Exception as e:
    print('error: cannot read %s/wmb545_per_page.csv (%s)' % (RD, type(e).__name__), file=sys.stderr); sys.exit(2)
cols = [c for c in rows[0] if c not in ('page_id', 'host')]
X = {c: np.array([float(r[c]) for r in rows]) for c in cols}
hosts = collections.defaultdict(list)
for k, r in enumerate(rows): hosts[r['host']].append(k)
hl = sorted(hosts); rng = np.random.default_rng(0)
def boot(d, n=20000):
    """host bootstrap: resample hosts with replacement, 20,000 draws, fixed seed; fast form using per-host sums and counts"""
    S = np.array([d[hosts[h]].sum() for h in hl]); C = np.array([len(hosts[h]) for h in hl], float)
    idx = rng.integers(0, len(hl), (n, len(hl)))
    return np.percentile(S[idx].sum(1) / C[idx].sum(1), [2.5, 97.5])
bad = 0
def chk(name, got, logged):
    global bad
    ok = abs(got - logged) <= TOL; bad += not ok
    print('%-52s recomputed %+.4f  logged %+.4f  %s' % (name, got, logged, 'ok' if ok else 'MISMATCH'))
print('A. WebMainBench-545, %d pages, word F1' % len(rows))
for c, v in (('final_orig', .9102), ('final_p1', .8884), ('final_clean', .8877), ('traf_orig', .8700), ('traf_clean', .8771), ('js_clean', .8486), ('drip_orig_fb', .9056), ('drip_clean_fb', .9010)): chk(c + ' mean', X[c].mean(), v)
for a, b, v, lo, hi in (('final_orig', 'traf_orig', .0402, .0276, .0534), ('final_clean', 'traf_clean', .0107, .0002, .0202)):
    d = X[a] - X[b]; ci = boot(d); chk('%s - %s' % (a, b), d.mean(), v)
    print('    host bootstrap 95%% interval here [%+.4f, %+.4f]; logged [%+.4f, %+.4f] (logged interval came from another bootstrap run; bounds may differ by about 0.001)' % (ci[0], ci[1], lo, hi))
print('    share of the original advantage that disappears after full cleaning: %.1f%% (logged claim 73.4%%)' % (100 * (1 - (X['final_clean'] - X['traf_clean']).mean() / (X['final_orig'] - X['traf_orig']).mean())))
print('\nB. Dose-response, native encoding, three replicates (page-level means)')
D = collections.defaultdict(dict)
try: _dr = list(csv.DictReader(gzip.open(os.path.join(RD, 'dose_response_per_page.csv.gz'), 'rt')))
except Exception as e:
    print('error: cannot read %s/dose_response_per_page.csv.gz (%s)' % (RD, type(e).__name__), file=sys.stderr); sys.exit(2)
for r in _dr:
    if r['encoding'] == 'unk': D[(r['replicate'], r['contaminated_pct'])].setdefault(r['condition'], {})[r['page_id']] = float(r['word_f1'])
def dm(d, a, b):
    ids = sorted(set(d[a]) & set(d[b])); return float(np.mean([d[a][i] - d[b][i] for i in ids]))
LOG = {  # Wb effect (P1W1 - P1W0), replicates 1/2/3
 '0': [-.0002, -.0002, -.0003],
 '25': [+.0252, +.0238, +.0245],
 '50': [+.0472, +.0483, +.0438],
 '100': [+.0594, +.0790, +.0647]}
for pct, wb in LOG.items():
    for j, rep in enumerate(('1', '2', '3')):
        d = D[(rep, pct)]
        chk('c%s rep%s Wb (P1W1 - P1W0)' % (pct, rep), dm(d, 'P1W1', 'P1W0'), wb[j])
print('\nC. Frozen-model intervention: model trained on original pages (100% contaminated), scored once per input state')
for k, v in (('P1W1', .9102), ('P0W0', .8377), ('N0', .8832), ('N1', .8940)):
    chk('pipeline control (replicate 0) cell %s' % k, float(np.mean(list(D[('0', '100')][k].values()))), v)
_tr = X['traf_orig'].mean(), X['traf_clean'].mean()
for lab, cell, t in (('original pages', 'P1W1', _tr[0]), ('markers removed, wrappers kept', 'P0W0', _tr[0]), ('fully cleaned pages', 'N0', _tr[1])):
    vals = [float(np.mean(list(D[(r, '100')][cell].values()))) - t for r in ('1', '2', '3')]
    print('    advantage over trafilatura, %-32s replicates %s mean %+.4f (descriptive, no logged claim)' % (lab, ' '.join('%+.4f' % v for v in vals), np.mean(vals)))
print('\n%s' % ('ALL CHECKS PASSED' if not bad else '%d MISMATCHES' % bad))
sys.exit(1 if bad else 0)
