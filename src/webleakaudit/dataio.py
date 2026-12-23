"""Reading JSONL datasets. Pages are data: they are parsed, never executed or rendered."""
import json
import random
from urllib.parse import urlparse


class InputError(Exception):
    """A problem with the user's input that we can explain in one line."""


def host_of(url):
    try:
        h = urlparse(url if '://' in url else '//' + url).netloc.lower()
    except ValueError:
        return None
    return (h[4:] if h.startswith('www.') else h) or None


def _count_lines(path):
    n = 0
    with open(path, 'rb') as f:
        for line in f:
            if line.strip():
                n += 1
    return n


def choose_indices(total, limit, seed):
    """Deterministic sample of non-empty line numbers (0-based among non-empty lines)."""
    if not limit or limit >= total:
        return None
    rng = random.Random(seed)
    return set(rng.sample(range(total), limit))


def read_pages(path, html_field='html', reference_field=None, url_field=None, host_field=None,
               limit=0, seed=0, reference_fn=None, id_field=None):
    """Yield dicts: id, html, reference (or None), host (or None). Samples `limit` pages if the file is larger."""
    try:
        total = _count_lines(path)
    except OSError as e:
        raise InputError('cannot read %s (%s)' % (path, e.strerror or type(e).__name__))
    if total == 0:
        raise InputError('%s has no lines' % path)
    chosen = choose_indices(total, limit, seed)
    idx = -1
    with open(path, encoding='utf-8', errors='replace') as f:
        for lineno, line in enumerate(f, 1):
            if not line.strip():
                continue
            idx += 1
            if chosen is not None and idx not in chosen:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                raise InputError('line %d is not valid JSON' % lineno)
            if not isinstance(row, dict):
                raise InputError('line %d is not a JSON object' % lineno)
            if html_field not in row:
                raise InputError('line %d has no field "%s". Fields found: %s. Use --html-field.'
                                 % (lineno, html_field, ', '.join(sorted(row)[:12])))
            html = row[html_field]
            if not isinstance(html, str):
                html = '' if html is None else str(html)
            ref = None
            if reference_field:
                if reference_field not in row:
                    raise InputError('line %d has no field "%s". Fields found: %s. Use --reference-field.'
                                     % (lineno, reference_field, ', '.join(sorted(row)[:12])))
                ref = row[reference_field]
                ref = '' if ref is None else (ref if isinstance(ref, str) else str(ref))
                if reference_fn:
                    ref = reference_fn(ref)
            host = None
            if host_field and isinstance(row.get(host_field), str):
                host = row[host_field].lower() or None
            elif url_field and isinstance(row.get(url_field), str):
                host = host_of(row[url_field])
            pid = str(row.get(id_field)) if id_field and row.get(id_field) is not None else str(lineno)
            yield dict(id=pid, html=html, reference=ref, host=host, line=lineno)


def first_row_fields(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if line.strip():
                try:
                    row = json.loads(line)
                except ValueError:
                    return []
                return sorted(row) if isinstance(row, dict) else []
    return []
