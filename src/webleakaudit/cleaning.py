"""Safe removal of explicitly supported annotation artifacts. Unknown features are never removed."""
import json
import os
import tempfile

from .dataio import InputError
from .signatures import SIGNATURES, BY_ID


def removable_ids():
    return [s.id for s in SIGNATURES if s.removable]


def clean_html(html, artifacts=None):
    """Return html with the chosen removable artifacts removed (default: all removable)."""
    ids = artifacts or removable_ids()
    for i in ids:
        sig = BY_ID.get(i)
        if sig is None or not sig.removable:
            raise InputError('"%s" is not a removable artifact. Choose from: %s' % (i, ', '.join(removable_ids())))
    # order matters: style blocks and wrappers first, then attributes and class tokens
    order = ['cc-extraStyle', 'marked-wrappers', 'cc-select', 'data-anno-uid', 'mark-selected', '__label']
    for i in order + [x for x in ids if x not in order]:
        if i in ids:
            html = BY_ID[i].strip(html)
    return html


def visible_text(html):
    from lxml import html as LH
    root = LH.fromstring(html.encode('utf-8'), parser=LH.HTMLParser(encoding='utf-8'))
    return ''.join(root.xpath('//text()[not(ancestor::style) and not(ancestor::script)]'))


def same_file(a, b):
    if os.path.realpath(a) == os.path.realpath(b):
        return True
    return os.path.exists(b) and os.path.samefile(a, b)


def clean_file(src, dst, html_field='html', artifacts=None, verify_text=False, force=False):
    """Write a NEW file with artifacts removed. Never edits the input. Output appears only if every page was processed."""
    if not os.path.isfile(src):
        raise InputError('input not found: %s' % src)
    if same_file(src, dst):
        raise InputError('output is the same file as the input (path, symbolic link or hard link). Refusing.')
    if os.path.exists(dst) and not force:
        raise InputError('output exists: %s (use --force to replace it)' % dst)
    ids = artifacts or removable_ids()
    pages = verified = unparsed = changed = 0
    mismatches = []
    d = os.path.dirname(os.path.abspath(dst)) or '.'
    fd, tmp = tempfile.mkstemp(prefix='.webleakaudit_', suffix='.tmp', dir=d)
    try:
        with open(src, encoding='utf-8', errors='replace') as f, os.fdopen(fd, 'w', encoding='utf-8') as out:
            for lineno, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    raise InputError('line %d is not valid JSON' % lineno)
                if not isinstance(row, dict) or not isinstance(row.get(html_field), str):
                    raise InputError('line %d has no text field "%s"' % (lineno, html_field))
                h = row[html_field]
                new = clean_html(h, ids)
                pages += 1
                changed += new != h
                if verify_text and new != h:
                    try:
                        if visible_text(h) == visible_text(new):
                            verified += 1
                        else:
                            mismatches.append(lineno)
                    except Exception:
                        unparsed += 1
                elif verify_text:
                    verified += 1
                row[html_field] = new
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
        if mismatches:
            raise InputError('visible text would change on %d pages (first lines: %s). Nothing was written.'
                             % (len(mismatches), ', '.join(map(str, mismatches[:5]))))
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return dict(pages=pages, changed=changed, verified=verified if verify_text else None, unparsed=unparsed if verify_text else None,
                artifacts=ids, output=dst)
