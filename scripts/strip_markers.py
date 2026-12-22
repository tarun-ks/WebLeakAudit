"""Remove annotation-tool markers from the html field of a WebMainBench-style JSONL file. Writes a NEW file; never edits the input.
Usage: python -I -B scripts/strip_markers.py in.jsonl out.jsonl [--level 1|2] [--force]
  level 1: delete the attributes cc-select and data-anno-uid and the class token mark-selected.
  level 2 (default): level 1, plus unwrap the tags marked-text and marked-tail (their text is kept) and delete the style block with id cc-extraStyle.
Safety: refuses if the output path is the input file (same path, symbolic link or hard link), refuses to overwrite an existing output unless --force is given,
and writes through a temporary file in the output folder that is renamed only after every line was processed. On any error the output is not created and the input is untouched.
Standard library; lxml is used only for the text-preservation check if it is installed.
Do not redistribute the output: the pages are third-party content."""
import argparse, json, os, random, re, sys, tempfile
ATTR = re.compile(r'''\s(?:cc-select|data-anno-uid)\s*=\s*(?:"[^"]*"|'[^']*')''')
CLS = re.compile(r'''(\sclass\s*=\s*)(?:"([^"]*)"|'([^']*)')''')
MARK = re.compile(r'</?marked-(?:text|tail)\b[^>]*>'); STYLE = re.compile(r'<style\s+id="cc-extraStyle"[^>]*>.*?</style>', re.S)
BAD = ('cc-select', 'data-anno-uid', 'mark-selected', 'marked-text', 'marked-tail', 'cc-extraStyle')
def _fix(m):
    v = m.group(2) if m.group(2) is not None else m.group(3)
    if 'mark-selected' not in v: return m.group(0)
    v = re.sub(r'\s+', ' ', re.sub(r'(?<![\w-])mark-selected(?![\w-])', '', v)).strip()
    return m.group(1) + '"' + v + '"' if v else ''
def strip(h, level=2):
    h = CLS.sub(_fix, ATTR.sub('', h))
    return h if level == 1 else MARK.sub('', STYLE.sub('', h))
def text(h):
    from lxml import html
    return ''.join(html.fromstring(h).xpath('//text()[not(ancestor::style) and not(ancestor::script)]'))
def same_file(a, b):
    if os.path.realpath(a) == os.path.realpath(b): return True
    return os.path.exists(b) and os.path.samefile(a, b)
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--level', type=int, default=2, choices=(1, 2)); ap.add_argument('--force', action='store_true', help='allow replacing an existing output file')
    ap.add_argument('--check-all', action='store_true', help='check text preservation on every page (default: a sample of up to 100)')
    a = ap.parse_args(argv)
    if not os.path.isfile(a.src): print('error: input not found: %s' % a.src, file=sys.stderr); return 2
    if same_file(a.src, a.dst): print('error: output is the same file as the input (path, symbolic link or hard link). Refusing.', file=sys.stderr); return 2
    if os.path.exists(a.dst) and not a.force: print('error: output exists: %s (use --force to replace it)' % a.dst, file=sys.stderr); return 2
    try: import lxml.html
    except ImportError: lxml = None
    left = dict.fromkeys(BAD, 0); n = same = checked = failed = 0; mism = []; rng = random.Random(1)
    d = os.path.dirname(os.path.abspath(a.dst)) or '.'
    fd, tmp = tempfile.mkstemp(prefix='.strip_', suffix='.tmp', dir=d)
    try:
        with open(a.src, encoding='utf-8') as f, os.fdopen(fd, 'w', encoding='utf-8') as o:
            for ln, l in enumerate(f, 1):
                if not l.strip(): continue
                try: r = json.loads(l); h = r['html']
                except (ValueError, KeyError, TypeError) as e: raise SystemExit('error: line %d is not valid JSON with an html field (%s)' % (ln, type(e).__name__))
                s = strip(h, a.level); n += 1
                for k in BAD: left[k] += k in s
                if lxml and (a.check_all or (checked < 100 and rng.random() < 0.5)):
                    try:
                        ok = text(h) == text(s); checked += 1; same += ok
                        if not ok: mism.append(r.get('track_id', ln))
                    except Exception: failed += 1
                r['html'] = s; o.write(json.dumps(r, ensure_ascii=False) + '\n')
        os.replace(tmp, a.dst)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise
    print('pages', n, '| pages still containing each string:', left)
    if not lxml: print('visible text check skipped: lxml is not installed')
    else: print('visible text identical on %d of %d checked pages%s%s' % (same, checked, '' if not mism else '; mismatches: %s' % mism[:20], '' if not failed else '; %d pages could not be parsed for the check' % failed))
    return 0
if __name__ == '__main__': sys.exit(main())
