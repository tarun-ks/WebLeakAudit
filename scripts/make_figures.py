"""Draw the two README figures as SVG from the released result tables. Standard library only.
Run from the repository root: python -I -B scripts/make_figures.py [--results-dir results] [--out-dir figures]
Writes figures/fig1_advantage.svg and figures/fig2_dose_response.svg. Every plotted number is computed here from
results/wmb545_per_page.csv and results/dose_response_per_page.csv.gz; nothing is typed in.
Exit code 0 on success, 2 when an input file is missing or unreadable."""
import argparse, collections, csv, gzip, os, random, sys
from xml.sax.saxutils import escape

INK, MUTED, GRID, BLUE, ORANGE, SURF = '#191919', '#666666', '#e4e4e4', '#257de0', '#f47230', '#ffffff'
REP_GREY = '#8a8a8a'
FONT = 'font-family="Helvetica, Arial, sans-serif"'


def mean(v): v = list(v); return sum(v) / len(v)


def fmt(v): return '0.000' if abs(v) < 0.0005 else '%+.3f' % v


def load(rd):
    try:
        wmb = list(csv.DictReader(open(os.path.join(rd, 'wmb545_per_page.csv'))))
        dose = list(csv.DictReader(gzip.open(os.path.join(rd, 'dose_response_per_page.csv.gz'), 'rt')))
        assert wmb and dose
    except Exception as e:
        print('error: cannot read result tables in %s (%s)' % (rd, type(e).__name__), file=sys.stderr); sys.exit(2)
    return wmb, dose


def host_bootstrap(rows, a, b, n=20000, seed=0):
    """95% interval of the mean paired difference, resampling hosts with replacement (per-host sums and counts)"""
    by = collections.defaultdict(list)
    for r in rows: by[r['host']].append(float(r[a]) - float(r[b]))
    hosts = sorted(by); S = [sum(by[h]) for h in hosts]; C = [len(by[h]) for h in hosts]
    rng = random.Random(seed); ms = []; H = len(hosts)
    for _ in range(n):
        s = c = 0
        for _ in range(H):
            k = rng.randrange(H); s += S[k]; c += C[k]
        ms.append(s / c)
    ms.sort(); return ms[int(0.025 * n)], ms[int(0.975 * n) - 1]


def cells(dose):
    """mean word F1 per (replicate, contaminated_pct, condition) for the native encoding"""
    acc = collections.defaultdict(list)
    for r in dose:
        if r['encoding'] == 'unk': acc[(r['replicate'], r['contaminated_pct'], r['condition'])].append(float(r['word_f1']))
    return {k: mean(v) for k, v in acc.items()}


class Svg:
    def __init__(self, w, h, title, desc):
        self.w, self.h, self.p = w, h, []
        self.head = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-labelledby="t d">'
                     '<title id="t">%s</title><desc id="d">%s</desc><rect width="%d" height="%d" fill="%s"/>'
                     % (w, h, w, h, escape(title), escape(desc), w, h, SURF))

    def add(self, s): self.p.append(s)

    def text(self, x, y, s, size=12, fill=INK, anchor='start', weight='normal'):
        self.add('<text x="%.1f" y="%.1f" font-size="%d" fill="%s" text-anchor="%s" font-weight="%s" %s>%s</text>' % (x, y, size, fill, anchor, weight, FONT, escape(s)))

    def line(self, x1, y1, x2, y2, stroke=GRID, w=1, dash=None):
        self.add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s"%s/>' % (x1, y1, x2, y2, stroke, w, ' stroke-dasharray="%s"' % dash if dash else ''))

    def rect(self, x, y, w, h, fill, rx=0):
        self.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" rx="%s"/>' % (x, y, w, h, fill, rx))

    def marker(self, x, y, kind, fill, r=5, ring=True):
        st = ' stroke="%s" stroke-width="2"' % SURF if ring else ''
        if kind == 'c': self.add('<circle cx="%.1f" cy="%.1f" r="%s" fill="%s"%s/>' % (x, y, r, fill, st))
        elif kind == 's': self.add('<rect x="%.1f" y="%.1f" width="%s" height="%s" fill="%s"%s/>' % (x - r, y - r, 2 * r, 2 * r, fill, st))
        else: self.add('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="%s"%s/>' % (x, y - r - 1, x - r - 1, y + r, x + r + 1, y + r, fill, st))

    def save(self, path):
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'w') as f: f.write(self.head + ''.join(self.p) + '</svg>\n')


def fig1(wmb, C, path):
    g = lambda c: mean(float(r[c]) for r in wmb)
    adv_o, adv_c = g('final_orig') - g('traf_orig'), g('final_clean') - g('traf_clean')
    ci_o, ci_c = host_bootstrap(wmb, 'final_orig', 'traf_orig'), host_bootstrap(wmb, 'final_clean', 'traf_clean')
    traf_o, traf_c = g('traf_orig'), g('traf_clean')
    reps = ('1', '2', '3')
    frozen = [  # label, per-replicate advantage of the 100%-contaminated (original-trained) model over trafilatura on the same pages
        ('Scored on original pages', [C[(r, '100', 'P1W1')] - traf_o for r in reps]),
        ('Markers removed, wrappers kept', [C[(r, '100', 'P0W0')] - traf_o for r in reps]),
        ('Fully cleaned pages', [C[(r, '100', 'N0')] - traf_c for r in reps])]
    lo, hi = -0.07, 0.07
    W, H, L, R = 920, 600, 300, 70
    s = Svg(W, H, 'Advantage over trafilatura, matched pipelines and frozen model',
            'Panel a: our model advantage over trafilatura on WebMainBench-545 is %+.4f with original training and scoring and %+.4f with fully cleaned training and scoring. '
            'Panel b: a model trained on original pages, scored on pages with markers removed, loses its advantage.' % (adv_o, adv_c))
    X = lambda v: L + (v - lo) / (hi - lo) * (W - L - R)
    s.text(24, 30, 'Advantage of our model over trafilatura on WebMainBench-545 (word F1)', 16, INK, weight='bold')
    s.text(24, 50, 'Each pipeline is compared with trafilatura on the same pages.', 12, MUTED)
    for panel, (y0, y1) in enumerate(((78, 250), (300, 500))):
        for v in (-0.06, -0.04, -0.02, 0, 0.02, 0.04, 0.06):
            s.line(X(v), y0 - 12, X(v), y1, GRID if v else MUTED, 1)
            if panel == 1: s.text(X(v), y1 + 20, '%+.2f' % v if v else '0', 11, MUTED, 'middle')
    s.text(24, 74, 'a  Matched pipelines: the model is retrained for each input state', 13, INK, weight='bold')
    for i, (lab, v, ci, col) in enumerate((('Trained and scored on original HTML', adv_o, ci_o, BLUE), ('Trained and scored on fully cleaned HTML', adv_c, ci_c, BLUE))):
        y = 112 + i * 62
        s.text(L - 14, y + 5, lab, 12, INK, 'end')
        s.rect(X(0), y - 14, X(v) - X(0), 28, col, 3)
        s.line(X(ci[0]), y, X(ci[1]), y, INK, 2); s.line(X(ci[0]), y - 6, X(ci[0]), y + 6, INK, 2); s.line(X(ci[1]), y - 6, X(ci[1]), y + 6, INK, 2)
        s.text(X(ci[1]) + 8, y + 5, '%+.4f' % v, 13, INK, weight='bold')
    s.text(L, 112 + 62 + 38, '%.0f%% smaller after cleaning (bars: mean; whiskers: 95%% host bootstrap)' % (100 * (1 - adv_c / adv_o)), 12, MUTED)
    s.text(24, 304 - 8, 'b  Frozen model: trained once on original pages (100% contaminated), inputs changed at scoring', 13, INK, weight='bold')
    for i, (lab, vals) in enumerate(frozen):
        y = 345 + i * 58
        s.text(L - 14, y + 5, lab, 12, INK, 'end')
        m = mean(vals)
        s.line(X(min(vals)), y, X(max(vals)), y, REP_GREY, 2)
        for k, v in enumerate(vals): s.marker(X(v), y, 'csT'[k], REP_GREY)
        s.line(X(m), y - 12, X(m), y + 12, ORANGE, 3)
        s.text(X(max(vals)) + 14, y + 5, 'mean %+.4f' % m, 13, INK, weight='bold')
    s.text(24, 548, 'Grey markers: replicates 1 (circle), 2 (square), 3 (triangle). Orange tick: mean.', 11, MUTED)
    s.text(24, 566, 'Trafilatura scores %.4f on original and marker-stripped pages and %.4f on cleaned pages.' % (traf_o, traf_c), 11, MUTED)
    s.text(24, 584, 'The frozen model also takes trafilatura and Readability.js outputs computed on the pass-1 pages as input features (Amendment 28).', 11, MUTED)
    s.save(path)
    return dict(adv_o=adv_o, adv_c=adv_c, ci_o=ci_o, ci_c=ci_c, frozen={l: v for l, v in frozen})


def fig2(C, path):
    pcts = ('0', '25', '50', '100'); reps = ('1', '2', '3')
    panels = [('a  Wrapper-bound marker effect', 'WebMainBench-545, word F1: marker on minus off', lambda r, p: C[(r, p, 'P1W1')] - C[(r, p, 'P1W0')], (-0.02, 0.10))]
    W, H = 780, 504
    s = Svg(W, H, 'Training contamination versus marker dependence',
            'Three replicates, four contamination shares of the WebMainBench training pages. The wrapper-bound marker effect rises as the contaminated share grows.')
    s.text(24, 30, 'Training contamination and marker dependence', 16, INK, weight='bold')
    s.text(24, 50, 'Share of WebMainBench training pages left with annotation markers. Three replicates, native tag encoding.', 12, MUTED)
    lx = 24
    for k, lab in enumerate(('replicate 1', 'replicate 2', 'replicate 3')):
        s.marker(lx + 6, 72, 'csT'[k], REP_GREY); s.text(lx + 18, 76, lab, 11, MUTED); lx += 100
    s.line(lx, 72, lx + 24, 72, BLUE, 3); s.text(lx + 30, 76, 'mean of replicates', 11, MUTED)
    pw, gap, x0 = 690, 40, 24
    out = {}
    for j, (ttl, sub, fn, (lo, hi)) in enumerate(panels):
        ox = x0 + j * (pw + gap) + 50; top, bot = 128, 400; w = pw - 50
        Y = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
        XP = lambda i: ox + 12 + i * (w - 24) / 3
        s.text(ox - 50, 104, ttl, 13, INK, weight='bold'); s.text(ox - 50, 118, sub, 10, MUTED)
        step = 0.02 if hi - lo <= 0.12 else (0.1 if hi - lo > 0.3 else 0.05)
        v = round(lo / step) * step
        while v <= hi + 1e-9:
            if v >= lo - 1e-9:
                s.line(ox, Y(v), ox + w, Y(v), MUTED if abs(v) < 1e-9 else GRID, 1)
                s.text(ox - 6, Y(v) + 4, '%+.2f' % v if abs(v) > 1e-9 else '0', 10, MUTED, 'end')
            v += step
        for i, p in enumerate(pcts): s.text(XP(i), bot + 18, p + '%', 11, MUTED, 'middle')
        s.text(ox + w / 2, bot + 38, 'contaminated training pages', 11, MUTED, 'middle')
        series = {r: [fn(r, p) for p in pcts] for r in reps}
        for k, r in enumerate(reps):
            s.add('<polyline points="%s" fill="none" stroke="%s" stroke-width="1.5" stroke-opacity="0.8"/>' % (' '.join('%.1f,%.1f' % (XP(i), Y(v)) for i, v in enumerate(series[r])), REP_GREY))
            for i, v in enumerate(series[r]): s.marker(XP(i), Y(v), 'csT'[k], REP_GREY, 4)
        mn = [mean(series[r][i] for r in reps) for i in range(4)]
        s.add('<polyline points="%s" fill="none" stroke="%s" stroke-width="3"/>' % (' '.join('%.1f,%.1f' % (XP(i), Y(v)) for i, v in enumerate(mn)), BLUE))
        s.text(XP(3) - 6, Y(mn[3]) - 12 if j == 0 else Y(mn[3]) + 24, fmt(mn[3]), 12, INK, 'end', 'bold')
        s.text(XP(0) + 6, Y(mn[0]) - 10, fmt(mn[0]), 11, MUTED)
        out[ttl] = dict(replicates=series, mean=mn)
    s.text(24, 466, 'Wrapper tags are made-up unknown tags around every text node. The three replicates differ in sampling and training seeds.', 11, MUTED)
    s.text(24, 484, 'The size of the effect differs between replicates. The direction is the same in all three.', 11, MUTED)
    s.save(path)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--results-dir', default='results'); ap.add_argument('--out-dir', default='figures')
    a = ap.parse_args(argv)
    wmb, dose = load(a.results_dir); C = cells(dose)
    r1 = fig1(wmb, C, os.path.join(a.out_dir, 'fig1_advantage.svg'))
    r2 = fig2(C, os.path.join(a.out_dir, 'fig2_dose_response.svg'))
    print('fig1: advantage original %+.4f [%+.4f, %+.4f]; fully cleaned %+.4f [%+.4f, %+.4f]' % (r1['adv_o'], *r1['ci_o'], r1['adv_c'], *r1['ci_c']))
    for l, v in r1['frozen'].items(): print('fig1 frozen model, %-32s replicates %s mean %+.4f' % (l, ' '.join('%+.4f' % x for x in v), mean(v)))
    for t, d in r2.items(): print('fig2 %-36s mean by share %s' % (t, ' '.join('%+.4f' % x for x in d['mean'])))
    print('wrote', os.path.join(a.out_dir, 'fig1_advantage.svg'), os.path.join(a.out_dir, 'fig2_dose_response.svg'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
