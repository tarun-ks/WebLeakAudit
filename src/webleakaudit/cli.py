"""Command line: webleakaudit scan | discover | clean."""
import argparse
import json
import os
import sys

from . import __version__
from . import api
from .dataio import InputError, first_row_fields
from .safeio import check_outputs
from .signatures import SIGNATURES


def _pct(x):
    return '%3d%%' % round(100 * x)


def _print_scan(res, out):
    w = out.write
    w('WebLeakAudit %s   scan\n\nPages %d' % (__version__, res['pages']))
    w('   Hosts %d\n' % res['hosts'] if res['hosts'] else '\n')
    ann = [r for r in res['signatures'] if r['kind'] == 'annotation']
    plug = [r for r in res['signatures'] if r['kind'] == 'plugin']
    w('\nKNOWN ANNOTATION ARTIFACTS\n')
    w('  %-46s %7s %12s\n' % ('Artifact', 'Pages', 'Occurrences'))
    for r in ann:
        w('  %-46s %7s %12d\n' % (r['label'], _pct(r['coverage']) if r['pages'] else '-', r['occurrences']))
    w('\nPLUGIN RESIDUE (not a label leak)\n')
    for r in plug:
        w('  %-46s %7s %12d\n' % (r['label'], _pct(r['coverage']) if r['pages'] else '-', r['occurrences']))
    found = [r for r in ann if r['pages']]
    if found:
        w('\nVerdict: annotation artifacts present. Explanation:\n')
        for r in found:
            w('  %s: %s (%s)\n' % (r['label'], r['explanation'], r['source']))
        w('\nNext: webleakaudit clean INPUT --output cleaned.jsonl --verify-text\n')
    else:
        w('\nVerdict: none of the documented annotation artifacts were found.\n')
        w('This does not prove the data is free of shortcuts. With a reference field you can look for unknown ones: webleakaudit discover INPUT --reference-field FIELD\n')


def _print_discover(res, out):
    w = out.write
    w('WebLeakAudit %s   discover\n\nPages %d (skipped %d)   Hosts %s   Candidate features %d   Whole-page F1 %.3f   %.1fs, %.0f MB\n'
      % (__version__, res['pages'], res['skipped_pages'], res['hosts'] if res.get('hosts_known') else 'unknown', res['candidate_features'], res['whole_page_f1'], res['seconds'], res['peak_memory_mb']))
    sections = (('known', 'KNOWN ANNOTATION ARTIFACTS'), ('review', 'REVIEW RECOMMENDED (unknown features that predict the reference across most pages and hosts)'),
                ('common_high', 'HIGH F1 BUT NOT FLAGGED (ordinary content features)'), ('common', 'NEXT BEST FEATURES (not flagged)'))
    for cls, title in sections:
        rows = [r for r in res['features'] if r['classification'] == cls]
        w('\n%s\n' % title)
        if not rows:
            w('  none\n')
            continue
        w('  %-34s %6s %6s %8s %7s %7s\n' % ('Feature', 'Pages', 'Hosts', 'Ref F1', 'Lift', 'Heldout'))
        for r in rows[:(4 if cls == 'common' else 10)]:
            extra = '' if len(r['members']) == 1 else '  (+%d same text)' % (len(r['members']) - 1)
            w('  %-34s %6s %6s %8.3f %+7.2f %7.3f%s\n' % (r['label'][:34], _pct(r['coverage']), '-' if r['hosts'] is None else r['hosts'], r['f1'], r['lift'], r['validation']['f1'], extra))
            if cls == 'common_high':
                w('      not flagged: %s\n' % '; '.join(r['why']))
    a = res.get('after_cleaning')
    if a:
        w('\nAFTER CLEANING (same pages, documented artifacts removed)\n  known artifacts remaining: %s\n  review candidates: %s\n'
          % (', '.join(a['known_remaining']) or 'none', ', '.join(x['label'] for x in a['review']) or 'none'))
    known = any(r['classification'] == 'known' for r in res['features'])
    review = any(r['classification'] == 'review' for r in res['features'])
    w('\nVerdict: %s\n' % ('annotation artifacts present.' if known else ('review recommended, not proof of leakage.' if review else 'nothing flagged.')))
    if known:
        w('Next: webleakaudit clean INPUT --output cleaned.jsonl --verify-text\n')


def build_parser():
    ap = argparse.ArgumentParser(prog='webleakaudit', description='Check whether an HTML extraction dataset contains its own answers.')
    ap.add_argument('--version', action='version', version='webleakaudit ' + __version__)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def common(p):
        p.add_argument('dataset', help='JSONL file, one page per line')
        p.add_argument('--html-field', default='html', help='field with the page HTML (default: html)')
        p.add_argument('--url-field', default=None, help='field with the page URL, used to count hosts (default: url if present)')
        p.add_argument('--host-field', default=None, help='field with a host name, instead of --url-field')
        p.add_argument('--max-pages', type=int, default=0, help='analyse a random sample of this many pages (0 = all)')
        p.add_argument('--seed', type=int, default=0)
        p.add_argument('--json', metavar='FILE', help='also write machine-readable results to a new file')
        p.add_argument('--force', action='store_true', help='replace existing --json/--report files (never the input)')
        p.add_argument('--quiet', action='store_true')
    s = sub.add_parser('scan', help='find documented annotation artifacts (no reference text needed)')
    common(s)
    s.add_argument('--fail-on', choices=('known', 'never'), default='known', help='exit status 1 when annotation artifacts are found (default) or never')
    s.add_argument('--min-share', type=float, default=0.01, help='share of pages an artifact must appear on before it counts for --fail-on (default 0.01)')
    d = sub.add_parser('discover', help='find unknown features that recover the reference text (needs a reference field)')
    common(d)
    d.add_argument('--reference-field', required=True, help='field with the reference main text')
    d.add_argument('--reference-markdown', action='store_true', help='reference is Markdown: ignore link targets and code fences')
    d.add_argument('--id-field', default=None)
    d.set_defaults(max_pages=200)
    d.add_argument('--report', metavar='FILE', help='write a self-contained HTML report to a new file')
    d.add_argument('--no-examples', action='store_true', help='leave page text out of the report and JSON')
    d.add_argument('--no-cleaned-comparison', action='store_true', help='skip the second pass on cleaned pages')
    d.add_argument('--fail-on', choices=('known', 'suspicious', 'never'), default='known',
                   help='exit status 1 for known artifacts (default), for known or unknown review candidates, or never')
    c = sub.add_parser('clean', help='remove documented annotation artifacts into a new file')
    c.add_argument('dataset')
    c.add_argument('--output', required=True, help='new file to write (never the input)')
    c.add_argument('--html-field', default='html')
    c.add_argument('--artifacts', default=None, help='comma-separated ids to remove (default: all removable). Known ids: ' + ', '.join(s.id for s in SIGNATURES if s.removable))
    c.add_argument('--verify-text', action='store_true', help='check that visible text is unchanged on every changed page; write nothing if it is not')
    c.add_argument('--force', action='store_true', help='replace an existing output file (never the input)')
    return ap


def _auto_url_field(args):
    if getattr(args, 'url_field', None) or getattr(args, 'host_field', None):
        return args.url_field
    fields = first_row_fields(args.dataset)
    return 'url' if 'url' in fields else None


def main(argv=None, out=None, err=None):
    out, err = out or sys.stdout, err or sys.stderr
    args = build_parser().parse_args(argv)
    try:
        if not os.path.isfile(args.dataset):
            raise InputError('input not found: %s' % args.dataset)
        # check every output path before doing any work
        if args.cmd in ('scan', 'discover'):
            check_outputs([args.dataset], {'--json': args.json, '--report': getattr(args, 'report', None)}, args.force)
        if args.cmd == 'scan':
            url = _auto_url_field(args)
            res = api.scan(args.dataset, args.html_field, url, args.host_field, args.max_pages, args.seed)
            _print_scan(res, out)
            if args.json:
                api.write_json(res, args.json, [args.dataset], args.force)
            from .scanning import verdict
            return 1 if args.fail_on == 'known' and verdict(res, args.min_share) else 0
        if args.cmd == 'discover':
            if args.reference_field not in first_row_fields(args.dataset):
                raise InputError('the first row has no field "%s". Fields found: %s' % (args.reference_field, ', '.join(first_row_fields(args.dataset)) or 'none'))
            url = _auto_url_field(args)

            def progress(stage, n):
                if not args.quiet and n % 25 == 0:
                    err.write('\r%s %d pages' % (stage, n))
                    err.flush()
            res = api.discover(args.dataset, args.reference_field, args.html_field, url, args.host_field, args.max_pages, args.seed,
                               args.reference_markdown, args.id_field, None, not args.no_examples, not args.no_cleaned_comparison, progress)
            if not args.quiet:
                err.write('\r' + ' ' * 40 + '\r')
            _print_discover(res, out)
            if args.report:
                api.write_report(res, args.report, not args.no_examples, [args.dataset], args.force)
                out.write('Report written to %s\n' % args.report)
            if args.json:
                api.write_json(res, args.json, [args.dataset], args.force)
            cl = {r['classification'] for r in res['features']}
            if args.fail_on == 'suspicious' and ({'known', 'review'} & cl):
                return 1
            return 1 if args.fail_on == 'known' and 'known' in cl else 0
        if args.cmd == 'clean':
            ids = [x.strip() for x in args.artifacts.split(',')] if args.artifacts else None
            summ = api.clean(args.dataset, args.output, args.html_field, ids, args.verify_text, args.force)
            out.write('Pages %d, changed %d. Wrote %s\n' % (summ['pages'], summ['changed'], summ['output']))
            if args.verify_text:
                out.write('Visible text verified unchanged on all %d changed pages.\n' % summ['verified'])
            out.write('Unknown features were not touched. Do not redistribute the output unless the pages may be shared.\n')
            return 0
    except InputError as e:
        err.write('error: %s\n' % e)
        return 2
    except BrokenPipeError:
        return 0
    return 2
