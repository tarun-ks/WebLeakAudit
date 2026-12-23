"""Self-contained HTML report. Everything from the audited pages is escaped. No network access, nothing is executed from the pages."""
import html
import json

CSS = """
body{font:15px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#1b1f24}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:28px 0 8px;border-bottom:1px solid #d8dee4;padding-bottom:4px}
.muted{color:#59636e}.banner{padding:12px 14px;border-radius:6px;margin:12px 0;border-left:5px solid}
.b-known{background:#fff1f0;border-color:#cf222e}.b-review{background:#fff8e1;border-color:#bf8700}.b-clean{background:#effbef;border-color:#1a7f37}
table{border-collapse:collapse;width:100%;margin:8px 0;font-size:14px}th,td{border-bottom:1px solid #e6e9ed;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#f6f8fa;cursor:pointer;white-space:nowrap}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
code,pre{font:13px ui-monospace,Menlo,Consolas,monospace}pre{background:#f6f8fa;padding:8px;border-radius:4px;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:4px 0}
details{margin:6px 0}summary{cursor:pointer}.tag{display:inline-block;padding:1px 7px;border-radius:10px;font-size:12px;border:1px solid}
.t-known{background:#fff1f0;border-color:#cf222e;color:#82071e}.t-review{background:#fff8e1;border-color:#bf8700;color:#6a4b00}.t-ok{background:#f6f8fa;border-color:#d0d7de;color:#59636e}
.ex{border:1px solid #e6e9ed;border-radius:6px;padding:8px 10px;margin:8px 0}.ex b{font-size:12px;text-transform:uppercase;color:#59636e}
"""
JS = """
document.querySelectorAll('table.sortable').forEach(function(t){t.querySelectorAll('th').forEach(function(th,i){th.addEventListener('click',function(){
var tb=t.tBodies[0],rows=Array.prototype.slice.call(tb.rows),asc=th.dataset.asc!=='1';th.dataset.asc=asc?'1':'0';
rows.sort(function(a,b){var x=a.cells[i].dataset.v||a.cells[i].textContent,y=b.cells[i].dataset.v||b.cells[i].textContent,nx=parseFloat(x),ny=parseFloat(y);
var c=(isNaN(nx)||isNaN(ny))?x.localeCompare(y):nx-ny;return asc?c:-c});rows.forEach(function(r){tb.appendChild(r)})})})});
"""


def e(x):
    return html.escape(str(x), quote=True)


def pct(x):
    return '%d%%' % round(100 * x)


def _table(rows, cols, empty):
    if not rows:
        return '<p class="muted">%s</p>' % e(empty)
    head = ''.join('<th class="%s">%s</th>' % ('n' if n else '', e(h)) for h, n, _ in cols)
    body = ''
    for r in rows:
        body += '<tr>' + ''.join('<td class="%s" data-v="%s">%s</td>' % ('n' if n else '', e(fn(r)[0]), fn(r)[1]) for h, n, fn in cols) + '</tr>'
    return '<table class="sortable"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (head, body)


def _feature_cols():
    return [('Feature', False, lambda r: (r['label'], '<code>%s</code>%s' % (e(r['label']), (' <span class="muted">(+%d same-text)</span>' % (len(r['members']) - 1)) if len(r['members']) > 1 else ''))),
            ('Pages', True, lambda r: (r['coverage'], pct(r['coverage']))),
            ('Hosts', True, lambda r: (r['hosts'] or 0, '-' if r['hosts'] is None else str(r['hosts']))),
            ('Reference F1', True, lambda r: (r['f1'], '%.3f' % r['f1'])),
            ('Dataset-wide F1 (0 if absent)', True, lambda r: (r['whole_f1'], '%.3f' % r['whole_f1'])),
            ('Lift', True, lambda r: (r['lift'], '%+.2f' % r['lift'])),
            ('Held-out hosts F1', True, lambda r: (r['validation']['f1'], '%.3f' % r['validation']['f1']))]


def render(res, include_examples=True):
    feats = res.get('features', [])
    known = [r for r in feats if r['classification'] == 'known']
    review = [r for r in feats if r['classification'] == 'review']
    high = [r for r in feats if r['classification'] == 'common_high']
    other = [r for r in feats if r['classification'] == 'common'][:8]
    if known:
        banner = ('b-known', 'Known annotation artifacts found: %s.' % ', '.join(sorted({l for r in known for l in [r['label']]})))
    elif review:
        banner = ('b-review', '%d unknown feature%s the reference on most pages and hosts. Review recommended. This is not proof of leakage.' % (len(review), ' predicts' if len(review) == 1 else 's predict'))
    else:
        banner = ('b-clean', 'No known annotation artifacts and no unknown feature that predicts the reference across most pages and hosts.')
    p = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
         '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'">',
         '<meta name="viewport" content="width=device-width,initial-scale=1"><title>WebLeakAudit report</title><style>%s</style></head><body>' % CSS,
         '<h1>WebLeakAudit report</h1><div class="muted">Version %s, schema %s. Generated locally. Nothing was uploaded.</div>' % (e(res.get('version', '')), e(res.get('schema_version', ''))),
         '<div class="banner %s"><b>%s</b></div>' % (banner[0], e(banner[1]))]
    hosts = res['hosts'] if res.get('hosts_known') else 'unknown (cross-site checks use pages)'
    p.append('<h2>Overview</h2><table><tbody>'
             '<tr><td>Pages analysed</td><td>%d (skipped: %d, no reference or unparseable)</td></tr>'
             '<tr><td>Hosts</td><td>%s</td></tr><tr><td>Candidate features</td><td>%d (%d after merging features that recover the same text)</td></tr>'
             '<tr><td>Reference F1 of the whole page text</td><td>%.3f (the bar a feature must beat)</td></tr>'
             '<tr><td>Fields</td><td>html <code>%s</code>, reference <code>%s</code></td></tr>'
             '<tr><td>Run</td><td>%.1f s, peak memory %.0f MB</td></tr></tbody></table>'
             % (res['pages'], res['skipped_pages'], e(hosts), res['candidate_features'], res['grouped_features'], res['whole_page_f1'],
                e(res.get('fields', {}).get('html', '')), e(res.get('fields', {}).get('reference', '')), res['seconds'], res['peak_memory_mb']))
    p.append('<h2>Known annotation artifacts</h2>')
    p.append(_table(known, _feature_cols(), 'None of the documented annotation artifacts matched a feature that recovers the reference.'))
    for r in known:
        p.append('<p><b>%s</b>: %s</p>' % (e(r['label']), e(' '.join(r['why']))))
    p.append('<h2>Review recommended</h2><p class="muted">Unknown features that pass every check: most pages, many hosts, a clear gain over the whole page, and the same result on hosts held out from the selection. '
             'They may be annotation traces or a content container shared by your data source. Look at the evidence before removing anything.</p>')
    p.append(_table(review, _feature_cols(), 'No unknown feature passed all checks.'))
    p.append('<h2>High-scoring features that were not flagged</h2><p class="muted">These recover the reference well where they exist. High F1 alone is not a leak: ordinary content containers do the same on the sites that use them.</p>')
    p.append(_table(high, _feature_cols() + [('Why not flagged', False, lambda r: ('', e('; '.join(r['why']))))], 'None.'))
    if other:
        p.append('<details><summary>Next best features (%d shown)</summary>%s</details>' % (len(other), _table(other, _feature_cols(), '')))
    if include_examples and any(r.get('examples') for r in known + review):
        p.append('<h2>Evidence</h2><p class="muted">Text below comes from your pages. Do not publish this report unless the data may be shared.</p>')
        for r in known + review:
            if not r.get('examples'):
                continue
            p.append('<h3><code>%s</code></h3>' % e(r['label']))
            if r.get('host_table'):
                p.append(_table(r['host_table'], [('Host', False, lambda x: (x['host'], '<code>%s</code>' % e(x['host']))), ('Pages', True, lambda x: (x['pages'], str(x['pages']))),
                                                  ('Reference F1', True, lambda x: (x['f1'], '%.3f' % x['f1']))], ''))
            for ex in r['examples']:
                p.append('<div class="ex"><b>Page %s%s, feature F1 %.3f, whole page F1 %.3f</b>'
                         '<details open><summary>Markup of the first matching element</summary><pre>%s</pre></details>'
                         '<div><b>Reference</b><pre>%s</pre></div><div><b>Text under the feature</b><pre>%s</pre></div></div>'
                         % (e(ex['page']), (' on ' + e(ex['host'])) if ex.get('host') else '', ex['f1'], ex['whole_page_f1'], e(ex['markup']), e(ex['reference']), e(ex['recovered'])))
    a = res.get('after_cleaning')
    if a:
        p.append('<h2>After cleaning</h2><p>Re-ran the same analysis with the documented removable artifacts stripped from the same %d pages.</p>' % a['pages'])
        p.append('<ul><li>Known artifacts still found: %s</li><li>Unknown review candidates: %s</li><li>Whole-page F1: %.3f</li></ul>'
                 % (e(', '.join(a['known_remaining']) or 'none'), e(', '.join(x['label'] for x in a['review']) or 'none'), a['whole_page_f1']))
        if a['best_remaining']:
            p.append(_table(a['best_remaining'], [('Best remaining feature', False, lambda x: (x['label'], '<code>%s</code>' % e(x['label']))),
                                                  ('Pages', True, lambda x: (x['coverage'], pct(x['coverage']))), ('Reference F1', True, lambda x: (x['f1'], '%.3f' % x['f1']))], ''))
    p.append('<h2>Suggested action</h2><ul>')
    if known:
        p.append('<li>Remove the known artifacts: <code>webleakaudit clean in.jsonl --output cleaned.jsonl --verify-text</code>. It checks that visible text does not change.</li>')
    if review:
        p.append('<li>Inspect the review candidates above. They are never removed automatically.</li>')
    if not known and not review:
        p.append('<li>Nothing to do. This is not a proof that the dataset has no shortcuts: the tool only sees HTML features it can enumerate.</li>')
    p.append('</ul><h2>How to read this</h2><p>The reference F1 of a feature is the word F1 between the text under the elements that carry it and the reference text, averaged over the pages that have it. '
             '<b>Lift</b> is its gain over the text of the whole page. <b>Held-out hosts</b> are hosts that were not used to select the feature (hosts are split by a hash). '
             'Thresholds: %s.</p>' % e(', '.join('%s=%s' % kv for kv in res['policy'].items())))
    data = json.dumps(res, ensure_ascii=True).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    p.append('<script type="application/json" id="data">%s</script><script>%s</script></body></html>' % (data, JS))
    return ''.join(p)
