"""Tests for the webleakaudit package. Synthetic data only. Run from the repository root:
python -I -B -W error::ResourceWarning -m unittest discover -s tests -v
"""
import contextlib
import html.parser
import io
import json
import os
import random
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
import webleakaudit as wla  # noqa: E402
from webleakaudit import cli, cleaning as wclean, signatures, text  # noqa: E402
from webleakaudit.dataio import InputError  # noqa: E402


def make_pages(n=60, hosts=20, marker=None, marker_kind='attr', article_hosts=5, seed=1, marker_share=1.0, extra_main=None):
    """Synthetic pages. Main text sits in four paragraphs. Navigation, sidebar and footer use other words.
    `marker` is put on the main paragraphs of a share of pages. Hosts below `article_hosts` wrap the main text in <article>."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        h = i % hosts
        words = lambda p, k, m=400: ' '.join('%s%d' % (p, rng.randint(0, m)) for _ in range(k))
        paras = [words('mw', 30) for _ in range(4)]
        use_marker = marker and rng.random() < marker_share
        if use_marker and marker_kind == 'attr':
            body = ''.join('<p %s="1">%s</p>' % (marker, p) for p in paras)
        elif use_marker and marker_kind == 'class':
            body = ''.join('<p class="x %s">%s</p>' % (marker, p) for p in paras)
        else:
            body = ''.join('<p>%s</p>' % p for p in paras)
        if extra_main:
            body += extra_main
        main = '<div class="c%d">%s</div>' % (h, body)
        if h < article_hosts:
            main = '<article>%s</article>' % main
        page = ('<html><head><title>t%d</title><script>var x=1;</script></head><body><div class="top"><p>%s</p></div>%s<div class="side"><p>%s</p></div><div class="foot"><p>%s</p></div></body></html>'
                % (i, words('nv', 40), main, words('sd', 40), words('ft', 20)))
        rows.append(dict(id='p%d' % i, html=page, reference=' '.join(paras), url='https://site%d.example.invalid/a%d' % (h, i)))
    return rows


def rd(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write_jsonl(path, rows):
    with open(path, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r) + '\n')


class Tmp(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.dir = self._d.name

    def tearDown(self):
        self._d.cleanup()

    def path(self, name):
        return os.path.join(self.dir, name)


class TextTests(unittest.TestCase):
    def test_f1(self):
        self.assertEqual(text.word_f1('a b c', 'a b c'), 1.0)
        self.assertEqual(text.word_f1('', 'a'), 0.0)
        self.assertEqual(text.word_f1('', ''), 1.0)
        self.assertAlmostEqual(text.word_f1('a b', 'a c'), 0.5)

    def test_markdown_links_and_fences(self):
        self.assertEqual(text.strip_markdown('see [this](http://x.example.invalid/a) now').strip(), 'see this now')
        self.assertNotIn('```', text.strip_markdown('a\n```\nb'))


class SignatureTests(unittest.TestCase):
    PAGE = ('<html><head><style id="cc-extraStyle">.x{}</style></head><body><div class="keep mark-selected other" cc-select="true" data-anno-uid="7">'
            '<marked-text>hello</marked-text> world<marked-tail> tail</marked-tail></div><p class="mark-selected">z</p></body></html>')

    def test_clean_removes_documented_artifacts(self):
        out = wclean.clean_html(self.PAGE)
        for s in ('cc-select', 'data-anno-uid', 'mark-selected', 'marked-text', 'marked-tail', 'cc-extraStyle'):
            self.assertNotIn(s, out)
        self.assertIn('class="keep other"', out)
        self.assertEqual(wclean.visible_text(self.PAGE), wclean.visible_text(out))
        self.assertEqual(wclean.clean_html(out), out)    # idempotent

    def test_class_token_boundaries(self):
        h = '<p class="mark-selected-not mark-selected">a</p>'
        self.assertEqual(signatures.strip_class_token('mark-selected')(h), '<p class="mark-selected-not">a</p>')

    def test_unknown_or_unsafe_artifact_is_refused(self):
        with self.assertRaises(InputError):
            wclean.clean_html(self.PAGE, ['immersive-translate'])
        with self.assertRaises(InputError):
            wclean.clean_html(self.PAGE, ['article'])

    def test_feature_names_map_to_signatures(self):
        self.assertEqual(signatures.known_for_feature('cls:mark-selected'), 'mark-selected')
        self.assertEqual(signatures.known_for_feature('val:__label=main'), '__label')
        self.assertEqual(signatures.known_for_feature('tag:marked-tail'), 'marked-wrappers')
        self.assertIsNone(signatures.known_for_feature('tag:article'))


class ScanTests(Tmp):
    def test_scan_counts_known_markers(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30, marker='cc-select'))
        r = wla.scan(p, url_field='url')
        row = {s['id']: s for s in r['signatures']}['cc-select']
        self.assertEqual(row['pages'], 30)
        self.assertEqual(row['occurrences'], 120)
        self.assertEqual(r['hosts'], 20)

    def test_scan_unknown_name_is_not_found(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30, marker='zx-q9'))
        self.assertEqual(sum(s['pages'] for s in wla.scan(p)['signatures']), 0)

    def test_demo_file_in_repository(self):
        r = wla.scan(os.path.join(ROOT, 'demo', 'demo.jsonl'))
        self.assertGreater({s['id']: s for s in r['signatures']}['cc-select']['pages'], 0)


class CleanTests(Tmp):
    def test_clean_file_writes_new_file_and_verifies_text(self):
        src, dst = self.path('a.jsonl'), self.path('b.jsonl')
        write_jsonl(src, make_pages(20, marker='cc-select'))
        before = rd(src)
        s = wla.clean(src, dst, verify_text=True)
        self.assertEqual(s['pages'], 20)
        self.assertEqual(s['changed'], 20)
        self.assertEqual(rd(src), before)
        self.assertNotIn('cc-select', rd(dst))

    def test_refuses_same_file_and_existing_output(self):
        src, dst = self.path('a.jsonl'), self.path('b.jsonl')
        write_jsonl(src, make_pages(12, marker='cc-select'))
        with self.assertRaises(InputError):
            wla.clean(src, src)
        os.symlink(src, self.path('link.jsonl'))
        with self.assertRaises(InputError):
            wla.clean(src, self.path('link.jsonl'), force=True)
        open(dst, 'w').close()
        with self.assertRaises(InputError):
            wla.clean(src, dst)
        wla.clean(src, dst, force=True)

    def test_text_change_aborts_and_leaves_nothing(self):
        src, dst = self.path('a.jsonl'), self.path('b.jsonl')
        rows = make_pages(12, marker='cc-select')
        rows[3]['html'] = rows[3]['html'].replace('</body>', '<pre> cc-select="x" visible</pre></body>')   # visible text contains the pattern
        write_jsonl(src, rows)
        with self.assertRaises(InputError) as cm:
            wla.clean(src, dst, verify_text=True)
        self.assertIn('visible text would change', str(cm.exception))
        self.assertFalse(os.path.exists(dst))
        self.assertEqual([f for f in os.listdir(self.dir) if f.startswith('.webleakaudit_')], [])

    def test_hard_link_to_input_is_refused(self):
        src = self.path('a.jsonl')
        write_jsonl(src, make_pages(12, marker='cc-select'))
        before = rd(src)
        os.link(src, self.path('hard.jsonl'))
        with self.assertRaises(InputError):
            wla.clean(src, self.path('hard.jsonl'), force=True)
        self.assertEqual(rd(src), before)

    def test_verify_text_aborts_when_a_changed_page_cannot_be_parsed(self):
        # <marked-text></marked-text> becomes an empty document after cleaning, which cannot be parsed and checked
        src, dst = self.path('a.jsonl'), self.path('b.jsonl')
        rows = make_pages(12, marker='cc-select')
        rows[5]['html'] = '<marked-text></marked-text>'
        write_jsonl(src, rows)
        with self.assertRaises(InputError) as cm:
            wla.clean(src, dst, verify_text=True)
        self.assertIn('could not be parsed', str(cm.exception))
        self.assertIn('Nothing was written', str(cm.exception))
        self.assertFalse(os.path.exists(dst))
        self.assertEqual([f for f in os.listdir(self.dir) if f.startswith('.webleakaudit_')], [])
        # without --verify-text the user has not asked for the check, so the file is written
        wla.clean(src, dst)
        self.assertTrue(os.path.exists(dst))

    def test_verify_text_unchanged_pages_need_no_check(self):
        src, dst = self.path('a.jsonl'), self.path('b.jsonl')
        rows = make_pages(12, marker='cc-select')
        rows[2]['html'] = ''            # cleaning leaves this page alone, so it needs no check
        write_jsonl(src, rows)
        s = wla.clean(src, dst, verify_text=True)
        self.assertEqual(s['changed'], 11)
        self.assertEqual(s['verified'], 11)


class DiscoverTests(Tmp):
    def discover(self, rows, **kw):
        p = self.path('d.jsonl')
        write_jsonl(p, rows)
        return wla.discover(p, 'reference', url_field='url', max_pages=0, **kw)

    def by_label(self, res, label):
        return [r for r in res['features'] if label in [m['label'] for m in r['members']]]

    def test_renamed_marker_is_found_without_its_name(self):
        for kind, label in (('attr', 'attribute zx-q9'), ('class', 'class zx-q9')):
            res = self.discover(make_pages(marker='zx-q9', marker_kind=kind))
            rows = self.by_label(res, label)
            self.assertEqual(len(rows), 1, kind)
            self.assertEqual(rows[0]['classification'], 'review')
            self.assertGreater(rows[0]['lift'], 0.15)

    def test_host_specific_container_is_not_flagged(self):
        res = self.discover(make_pages(marker=None, article_hosts=5))
        art = self.by_label(res, '<article>')
        self.assertTrue(art)
        self.assertEqual(art[0]['classification'], 'common_high')
        self.assertIn('present on only', ' '.join(art[0]['why']))
        self.assertEqual([r for r in res['features'] if r['classification'] in ('known', 'review')], [])

    def test_known_signature_is_labelled_known(self):
        res = self.discover(make_pages(marker='cc-select'))
        known = [r for r in res['features'] if r['classification'] == 'known']
        self.assertEqual([r['signature_ids'] for r in known], [['cc-select']])
        self.assertIn('after_cleaning', res)
        self.assertEqual(res['after_cleaning']['known_remaining'], [])

    def test_partial_coverage_is_listed_but_not_flagged(self):
        res = self.discover(make_pages(marker='zx-q9', marker_share=0.3, seed=3))
        row = self.by_label(res, 'attribute zx-q9')[0]
        self.assertEqual(row['classification'], 'common_high')
        self.assertLess(row['coverage'], 0.5)

    def test_whole_page_is_not_a_leak(self):
        rows = make_pages(marker=None, article_hosts=0)
        for r in rows:
            r['reference'] = ' '.join(__import__('re').findall(r'\w+', r['html'].split('<body>')[1]))   # reference = all visible words
        res = self.discover(rows)
        self.assertEqual([r for r in res['features'] if r['classification'] in ('known', 'review')], [])

    def test_deterministic_json(self):
        a = self.discover(make_pages(marker='zx-q9'))
        b = self.discover(make_pages(marker='zx-q9'))
        for r in (a, b):
            r.pop('seconds'); r.pop('peak_memory_mb')
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_result_has_documented_keys(self):
        res = self.discover(make_pages(marker='zx-q9'))
        for k in ('schema_version', 'version', 'pages', 'hosts', 'candidate_features', 'whole_page_f1', 'policy', 'features'):
            self.assertIn(k, res)
        for k in ('feature', 'label', 'classification', 'coverage', 'f1', 'whole_f1', 'lift', 'hosts', 'host_agreement', 'validation', 'discovery', 'members', 'why'):
            self.assertIn(k, res['features'][0])
        json.dumps(res)

    def test_too_few_pages_is_an_input_error(self):
        with self.assertRaises(InputError):
            self.discover(make_pages(5, hosts=5))

    def test_pages_without_reference_are_skipped(self):
        rows = make_pages(40)
        for r in rows[:5]:
            r['reference'] = ''
        res = self.discover(rows)
        self.assertEqual(res['pages'], 35)
        self.assertEqual(res['skipped_pages'], 5)

    def test_sampling_is_deterministic_and_bounded(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(60))
        a = wla.discover(p, 'reference', max_pages=25, seed=4, examples=False, compare_cleaned=False)
        b = wla.discover(p, 'reference', max_pages=25, seed=4, examples=False, compare_cleaned=False)
        self.assertEqual(a['pages'], 25)
        self.assertEqual([r['feature'] for r in a['features']], [r['feature'] for r in b['features']])

    def test_no_host_information_is_handled(self):
        rows = make_pages(marker='zx-q9')
        for r in rows:
            del r['url']
        res = wla.discover(self.write(rows), 'reference', max_pages=0)
        self.assertFalse(res['hosts_known'])
        self.assertIsNone(res['hosts'])

    def write(self, rows):
        p = self.path('x.jsonl')
        write_jsonl(p, rows)
        return p


class ReportTests(Tmp):
    EVIL = '<script>alert(1)</script><img src=x onerror=alert(2)>'

    def test_untrusted_page_content_is_escaped(self):
        rows = make_pages(marker='zx-q9')
        for r in rows:
            r['html'] = r['html'].replace('<p zx-q9="1">', '<p zx-q9="1" title="&quot;><b>x</b>"><i>%s</i>' % self.EVIL, 1)
            r['reference'] += ' ' + self.EVIL
        p = self.path('d.jsonl')
        write_jsonl(p, rows)
        res = wla.discover(p, 'reference', url_field='url', max_pages=0)
        out = self.path('r.html')
        wla.write_report(res, out)
        doc = rd(out)
        self.assertNotIn('<img', doc)
        self.assertNotIn('onerror=alert', doc.replace('onerror=alert(2)&gt;', ''))
        self.assertNotIn('<script>alert', doc)

        class P(html.parser.HTMLParser):
            scripts = 0

            def handle_starttag(self, tag, attrs):
                if tag == 'script':
                    P.scripts += 1
        P().feed(doc)
        self.assertEqual(P.scripts, 2)                       # our data block and our sort script, nothing else
        self.assertIn('Content-Security-Policy', doc)
        self.assertNotIn('http://', doc)
        self.assertNotIn('https://site', doc.split('<script type="application/json"')[0])   # no external fetches

    def test_report_without_examples_has_no_page_text(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(marker='zx-q9'))
        res = wla.discover(p, 'reference', url_field='url', max_pages=0, examples=False)
        out = self.path('r.html')
        wla.write_report(res, out, include_examples=False)
        doc = rd(out)
        self.assertNotIn('mw', doc.split('<h2>How to read this')[0].replace('attribute zx-q9', ''))


class CliTests(Tmp):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(list(argv), out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def test_scan_exit_codes(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30, marker='cc-select'))
        code, out, _ = self.run_cli('scan', p)
        self.assertEqual(code, 1)
        self.assertIn('annotation artifacts present', out)
        self.assertEqual(self.run_cli('scan', p, '--fail-on', 'never')[0], 0)
        write_jsonl(p, make_pages(30))
        self.assertEqual(self.run_cli('scan', p)[0], 0)

    def test_missing_file_and_missing_field(self):
        self.assertEqual(self.run_cli('scan', self.path('nope.jsonl'))[0], 2)
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30))
        code, _, err = self.run_cli('discover', p, '--reference-field', 'answer')
        self.assertEqual(code, 2)
        self.assertIn('Fields found', err)

    def test_discover_writes_report_and_json_and_exit_policy(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(marker='zx-q9'))
        rep, js = self.path('r.html'), self.path('r.json')
        code, out, _ = self.run_cli('discover', p, '--reference-field', 'reference', '--max-pages', '0', '--report', rep, '--json', js, '--quiet')
        self.assertEqual(code, 0)                                  # unknown candidates do not fail by default
        self.assertIn('REVIEW RECOMMENDED', out)
        self.assertTrue(os.path.getsize(rep) > 1000)
        self.assertEqual(json.loads(rd(js))['mode'], 'discover')
        self.assertEqual(self.run_cli('discover', p, '--reference-field', 'reference', '--max-pages', '0', '--quiet', '--fail-on', 'suspicious')[0], 1)

    def test_clean_command(self):
        p, o = self.path('d.jsonl'), self.path('o.jsonl')
        write_jsonl(p, make_pages(20, marker='cc-select'))
        code, out, _ = self.run_cli('clean', p, '--output', o, '--verify-text')
        self.assertEqual(code, 0)
        self.assertIn('Unknown features were not touched', out)
        self.assertEqual(self.run_cli('clean', p, '--output', o)[0], 2)      # exists

    def test_outputs_never_overwrite_the_input(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30, marker='cc-select'))
        before = rd(p)
        os.symlink(p, self.path('sym.jsonl'))
        os.link(p, self.path('hard.jsonl'))
        for target in (p, self.path('sym.jsonl'), self.path('hard.jsonl'), os.path.join(self.dir, '.', 'd.jsonl')):
            for force in ([], ['--force']):
                code, _, err = self.run_cli('scan', p, '--json', target, *force)
                self.assertEqual(code, 2, (target, force))
                self.assertIn('same file as the input', err)
                for flag in ('--report', '--json'):
                    code, _, err = self.run_cli('discover', p, '--reference-field', 'reference', '--quiet', flag, target, *force)
                    self.assertEqual(code, 2, (flag, target, force))
                    self.assertIn('same file as the input', err)
                self.assertEqual(rd(p), before)
        self.assertEqual([f for f in os.listdir(self.dir) if f.startswith('.webleakaudit_')], [])

    def test_report_and_json_must_be_different_files(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30, marker='cc-select'))
        x = self.path('x.out')
        code, _, err = self.run_cli('discover', p, '--reference-field', 'reference', '--quiet', '--report', x, '--json', x)
        self.assertEqual(code, 2)
        self.assertIn('same file', err)
        self.assertFalse(os.path.exists(x))
        os.symlink(x, self.path('y.out'))
        code, _, err = self.run_cli('discover', p, '--reference-field', 'reference', '--quiet', '--report', x, '--json', self.path('y.out'))
        self.assertEqual(code, 2)

    def test_existing_output_needs_force_and_nothing_is_written_on_refusal(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30, marker='cc-select'))
        js = self.path('r.json')
        with open(js, 'w') as f:
            f.write('keep me')
        code, out, err = self.run_cli('scan', p, '--json', js)
        self.assertEqual(code, 2)
        self.assertIn('--force', err)
        self.assertEqual(out, '')                      # refused before any work or report
        self.assertEqual(rd(js), 'keep me')
        self.assertEqual(self.run_cli('scan', p, '--json', js, '--force')[0], 1)
        self.assertEqual(json.loads(rd(js))['mode'], 'scan')

    def test_missing_folder_and_folder_as_output(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30))
        self.assertEqual(self.run_cli('scan', p, '--json', self.path('nope/r.json'))[0], 2)
        self.assertEqual(self.run_cli('scan', p, '--json', self.dir)[0], 2)

    def test_api_report_protects_the_dataset(self):
        p = self.path('d.jsonl')
        write_jsonl(p, make_pages(30, marker='zx-q9'))
        before = rd(p)
        res = wla.discover(p, 'reference', max_pages=0)
        with self.assertRaises(InputError):
            wla.write_report(res, p, protect=[p], force=True)
        with self.assertRaises(InputError):
            wla.write_json(res, p, protect=[p], force=True)
        self.assertEqual(rd(p), before)
        out = self.path('r.html')
        wla.write_report(res, out)
        with self.assertRaises(InputError):
            wla.write_report(res, out)                  # exists
        wla.write_report(res, out, force=True)

    def test_clean_command_refuses_unverifiable_page(self):
        p, o = self.path('d.jsonl'), self.path('o.jsonl')
        rows = make_pages(20, marker='cc-select')
        rows[4]['html'] = '<marked-text></marked-text>'
        write_jsonl(p, rows)
        code, _, err = self.run_cli('clean', p, '--output', o, '--verify-text')
        self.assertEqual(code, 2)
        self.assertIn('could not be parsed', err)
        self.assertFalse(os.path.exists(o))

    def test_version(self):
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main(['--version'])


if __name__ == '__main__':
    unittest.main()
