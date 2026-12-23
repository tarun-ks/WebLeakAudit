"""Safe removal of explicitly supported annotation artifacts. Unknown features are never removed."""
import json
import os

from .dataio import InputError
from .safeio import AtomicWriter, check_outputs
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


def clean_file(src, dst, html_field='html', artifacts=None, verify_text=False, force=False):
    """Write a NEW file with artifacts removed. Never edits the input.

    The output appears only if every page was processed. With verify_text, every changed page must be
    parsed and its visible text must be identical before and after; otherwise nothing is written.
    """
    if not os.path.isfile(src):
        raise InputError('input not found: %s' % src)
    check_outputs([src], {'output': dst}, force)
    ids = artifacts or removable_ids()
    pages = verified = changed = 0
    mismatches = []
    unverifiable = []
    with AtomicWriter(dst, [src], force, 'output') as out:
        with open(src, encoding='utf-8', errors='replace') as f:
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
                if new != h:
                    changed += 1
                    if verify_text:
                        try:
                            same = visible_text(h) == visible_text(new)
                        except Exception:
                            unverifiable.append(lineno)
                        else:
                            if same:
                                verified += 1
                            else:
                                mismatches.append(lineno)
                row[html_field] = new
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
        if mismatches:
            raise InputError('visible text would change on %d pages (first lines: %s). Nothing was written.'
                             % (len(mismatches), ', '.join(map(str, mismatches[:5]))))
        if unverifiable:
            raise InputError('%d changed pages could not be parsed, so their text could not be verified (first lines: %s). Nothing was written.'
                             % (len(unverifiable), ', '.join(map(str, unverifiable[:5]))))
        out.commit()
    return dict(pages=pages, changed=changed, verified=verified if verify_text else None, artifacts=ids, output=dst)
