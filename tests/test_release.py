"""Regression tests. Run from the repository root: python -I -B -m unittest discover -s tests -v
Uses only the standard library plus numpy and lxml (the packages in requirements.txt). Synthetic data only (demo/demo.jsonl)."""
import csv, gzip, json, os, re, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'scripts'); DEMO = os.path.join(ROOT, 'demo', 'demo.jsonl')
sys.path.insert(0, S)
import strip_markers as sm
def rd(path, mode='rb'):
    with open(path, mode) as f: return f.read()
def wr(path, text):
    with open(path, 'w') as f: f.write(text)
def run(*args):
    return subprocess.run([sys.executable, '-I', '-B'] + list(args), capture_output=True, text=True, cwd=ROOT)
class Tmp(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True)
    def p(self, n): return os.path.join(self.d, n)
    def copy_demo(self, n='in.jsonl'): shutil.copy(DEMO, self.p(n)); return self.p(n)
class StripSafety(Tmp):
    def test_same_path_rejected_and_input_intact(self):
        f = self.copy_demo(); before = rd(f); r = run(os.path.join(S, 'strip_markers.py'), f, f)
        self.assertEqual(r.returncode, 2); self.assertEqual(rd(f), before)
    def test_symlink_alias_rejected(self):
        f = self.copy_demo(); os.symlink(f, self.p('alias.jsonl')); before = rd(f)
        r = run(os.path.join(S, 'strip_markers.py'), f, self.p('alias.jsonl'))
        self.assertEqual(r.returncode, 2); self.assertEqual(rd(f), before)
    def test_hardlink_alias_rejected(self):
        f = self.copy_demo(); os.link(f, self.p('hard.jsonl')); before = rd(f)
        r = run(os.path.join(S, 'strip_markers.py'), f, self.p('hard.jsonl'))
        self.assertEqual(r.returncode, 2); self.assertEqual(rd(f), before)
    def test_relative_path_alias_rejected(self):
        f = self.copy_demo(); before = rd(f)
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(S, 'strip_markers.py'), 'in.jsonl', './in.jsonl'], capture_output=True, text=True, cwd=self.d)
        self.assertEqual(r.returncode, 2); self.assertEqual(rd(f), before)
    def test_existing_output_refused_unless_force(self):
        f = self.copy_demo(); wr(self.p('out.jsonl'), 'keep me')
        r = run(os.path.join(S, 'strip_markers.py'), f, self.p('out.jsonl'))
        self.assertEqual(r.returncode, 2); self.assertEqual(rd(self.p('out.jsonl'), 'r'), 'keep me')
        r = run(os.path.join(S, 'strip_markers.py'), f, self.p('out.jsonl'), '--force')
        self.assertEqual(r.returncode, 0); self.assertNotEqual(rd(self.p('out.jsonl'), 'r'), 'keep me')
    def test_bad_input_creates_no_output_and_no_temp_file(self):
        f = self.p('bad.jsonl'); lines = rd(DEMO, 'r').splitlines(); wr(f, '\n'.join(lines[:2] + ['{not json'] + lines[3:]) + '\n')
        before = rd(f); r = run(os.path.join(S, 'strip_markers.py'), f, self.p('out.jsonl'))
        self.assertNotEqual(r.returncode, 0); self.assertFalse(os.path.exists(self.p('out.jsonl')))
        self.assertEqual([x for x in os.listdir(self.d) if x not in ('bad.jsonl',)], []); self.assertEqual(rd(f), before)
    def test_missing_input(self):
        r = run(os.path.join(S, 'strip_markers.py'), self.p('nope.jsonl'), self.p('out.jsonl')); self.assertEqual(r.returncode, 2)
class StripBehaviour(Tmp):
    def test_markers_removed_text_preserved_all_pages(self):
        f = self.copy_demo(); out = self.p('out.jsonl'); r = run(os.path.join(S, 'strip_markers.py'), f, out, '--check-all')
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('identical on 6 of 6', r.stdout)
        for l in rd(out, 'r').splitlines():
            h = json.loads(l)['html']
            for k in sm.BAD: self.assertNotIn(k, h)
    def test_level1_keeps_wrappers(self):
        f = self.copy_demo(); out = self.p('out.jsonl'); self.assertEqual(run(os.path.join(S, 'strip_markers.py'), f, out, '--level', '1').returncode, 0)
        h = json.loads(rd(out, 'r').splitlines()[0])['html']; self.assertIn('<marked-text', h); self.assertNotIn('cc-select', h); self.assertIsNone(re.search(r'class="[^"]*mark-selected', h))
    def test_idempotent(self):
        h = json.loads(rd(DEMO, 'r').splitlines()[0])['html']; once = sm.strip(h); self.assertEqual(sm.strip(once), once)
    def test_does_not_touch_other_classes(self):
        h = '<p class="a mark-selected b" cc-select="true">x</p><p class="keep">y</p>'; s = sm.strip(h, 1)
        self.assertIn('class="a b"', s); self.assertIn('class="keep"', s)
class Audit(Tmp):
    def test_audit_counts_on_demo(self):
        r = run(os.path.join(S, 'audit_markers.py'), DEMO); self.assertEqual(r.returncode, 0)
        self.assertIn('pages 6', r.stdout); self.assertRegex(r.stdout, r'cc-select="true"\s+6\s+12\b'); self.assertRegex(r.stdout, r'<marked-text\s+6\s+12\b')
    def test_marker_only_f1_on_demo(self):
        import marker_only_f1 as mf, io, contextlib
        with contextlib.redirect_stdout(io.StringIO()): rows = mf.main([DEMO])
        mean = lambda k: sum(rows[k]) / len(rows[k])
        self.assertAlmostEqual(mean('all_class'), 1.0, places=3); self.assertAlmostEqual(mean('surviving_class'), 0.7366, places=3)
    def test_marker_f1_after_strip_is_zero_signal(self):
        f = self.copy_demo(); out = self.p('c.jsonl'); run(os.path.join(S, 'strip_markers.py'), f, out)
        import marker_only_f1 as mf, io, contextlib
        with contextlib.redirect_stdout(io.StringIO()): rows = mf.main([out])
        self.assertEqual(sum(rows['all_class']) / len(rows['all_class']), 0.0)
class Verify(Tmp):
    def results_copy(self):
        d = self.p('res'); shutil.copytree(os.path.join(ROOT, 'results'), d); return d
    def test_passes_on_released_results(self):
        r = run(os.path.join(S, 'verify_headline.py')); self.assertEqual(r.returncode, 0, r.stdout[-400:]); self.assertIn('ALL CHECKS PASSED', r.stdout)
    def test_fails_nonzero_when_a_score_is_corrupted(self):
        d = self.results_copy(); f = os.path.join(d, 'wmb545_per_page.csv'); rows = list(csv.reader(rd(f, 'r').splitlines()))
        for r in rows[1:]: r[4] = '0.000000'                      # final_clean column set to zero
        with open(f, 'w', newline='') as fh: csv.writer(fh).writerows(rows)
        r = run(os.path.join(S, 'verify_headline.py'), '--results-dir', d); self.assertEqual(r.returncode, 1); self.assertIn('MISMATCH', r.stdout)
    def test_missing_file_is_exit_2(self):
        d = self.results_copy(); os.remove(os.path.join(d, 'dose_response_per_page.csv.gz'))
        self.assertEqual(run(os.path.join(S, 'verify_headline.py'), '--results-dir', d).returncode, 2)
class Figures(Tmp):
    def test_figures_are_drawn_from_tables_and_match_headline(self):
        r = run(os.path.join(S, 'make_figures.py'), '--out-dir', self.p('fig')); self.assertEqual(r.returncode, 0, r.stderr[-300:])
        self.assertIn('original +0.0402', r.stdout); self.assertIn('fully cleaned +0.0107', r.stdout)
        for n in ('fig1_advantage.svg', 'fig2_dose_response.svg'):
            t = rd(self.p('fig/' + n), 'r'); self.assertTrue(t.startswith('<svg')); self.assertIn('</svg>', t)
    def test_missing_table_is_exit_2(self):
        os.makedirs(self.p('empty')); self.assertEqual(run(os.path.join(S, 'make_figures.py'), '--results-dir', self.p('empty'), '--out-dir', self.p('f')).returncode, 2)
class Provenance(unittest.TestCase):
    def test_checksums_match(self):
        import hashlib
        lines = [l.split('  ', 1) for l in rd(os.path.join(ROOT, 'SHA256SUMS'), 'r').splitlines() if l.strip()]
        self.assertGreaterEqual(len(lines), 4)
        for h, path in lines: self.assertEqual(hashlib.sha256(rd(os.path.join(ROOT, path))).hexdigest(), h, path)
    def test_no_internal_files_or_local_paths_in_public_tree(self):
        self.assertFalse(os.path.exists(os.path.join(ROOT, 'docs', 'internal')))
        bad = re.compile(r'/Users/|docs/internal|CLEAN_CHECKOUT_TEST|MAINTAINER_NOTE_DRAFT')
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [d for d in dn if d not in ('.git', '__pycache__')]
            for f in fn:
                if f.endswith(('.gz', '.pyc')) or f in ('test_release.py', 'test_webleakaudit.py'): continue
                try: t = rd(os.path.join(dp, f), 'r')
                except UnicodeDecodeError: continue
                self.assertIsNone(bad.search(t), os.path.join(dp, f))
class Pseudonyms(unittest.TestCase):
    """The released tables carry pseudonymous identifiers only, and the pseudonyms keep the pairing and grouping."""
    UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', re.I)
    def _wmb(self):
        import csv
        with open(os.path.join(ROOT, 'results', 'wmb545_per_page.csv')) as f: return list(csv.DictReader(f))
    def _dose(self):
        import csv, gzip
        with gzip.open(os.path.join(ROOT, 'results', 'dose_response_per_page.csv.gz'), 'rt') as f: return list(csv.DictReader(f))
    def test_identifier_formats(self):
        w = self._wmb(); self.assertEqual(len(w), 545)
        for r in w:
            self.assertRegex(r['page_id'], r'^pg_[0-9a-f]{12}$'); self.assertRegex(r['host'], r'^h_[0-9a-f]{10}$')
        self.assertEqual(len({r['page_id'] for r in w}), 545)
        for r in self._dose(): self.assertRegex(r['page_id'], r'^pg_[0-9a-f]{12}$')
    def test_every_cell_covers_the_same_pages(self):
        from collections import defaultdict
        d = defaultdict(set)
        for r in self._dose(): d[(r['replicate'], r['contaminated_pct'], r['encoding'], r['condition'])].add(r['page_id'])
        wmb = {r['page_id'] for r in self._wmb()}
        for k, v in d.items():
            if k[3].startswith(('P', 'N')): self.assertEqual(v, wmb, k)   # six WebMainBench cells: the same 545 pages everywhere
    def test_rows_are_not_in_a_fixed_original_order(self):
        w = [r['page_id'] for r in self._wmb()]; self.assertEqual(w, sorted(w))
    def test_no_uuid_url_or_host_name_in_public_text(self):
        bad = re.compile(r'https?://(?!(?:github\.com|huggingface\.co|(?:[\w-]+\.)?example\.invalid|www\.apache\.org|www\.w3\.org|creativecommons\.org|citation-file-format\.github\.io|doi\.org|arxiv\.org)[/"\s)])[^\s)>\]"]+')
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [d for d in dn if d not in ('.git', '__pycache__')]
            for f in fn:
                if f.endswith(('.gz', '.pyc', '.svg')) or f in ('test_release.py', 'test_webleakaudit.py'): continue
                try: t = rd(os.path.join(dp, f), 'r')
                except UnicodeDecodeError: continue
                self.assertIsNone(self.UUID.search(t), os.path.join(dp, f))
                m = bad.search(t); self.assertIsNone(m, (os.path.join(dp, f), m and m.group(0)))
    def test_no_mapping_or_key_in_public_tree(self):
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [d for d in dn if d not in ('.git', '__pycache__')]
            for f in fn: self.assertNotIn(f, ('id_map.csv', 'pseudonym_key.hex'))
class Links(unittest.TestCase):
    def test_relative_markdown_links_resolve(self):
        link = re.compile(r'\[[^\]]*\]\(([^)\s]+)\)'); missing = []
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [d for d in dn if d not in ('.git', '__pycache__')]
            for f in fn:
                if not f.endswith('.md'): continue
                for target in link.findall(rd(os.path.join(dp, f), 'r')):
                    if re.match(r'[a-z]+:|#', target): continue
                    if not os.path.exists(os.path.normpath(os.path.join(dp, target.split('#')[0]))): missing.append((f, target))
        self.assertEqual(missing, [])
if __name__ == '__main__': unittest.main()
