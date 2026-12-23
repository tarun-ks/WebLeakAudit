"""Safe output files. The input dataset is never overwritten, and outputs appear only when complete."""
import os
import tempfile

from .dataio import InputError


def _same(a, b):
    """True if a and b are the same file: same path, symbolic link, or hard link."""
    if os.path.realpath(a) == os.path.realpath(b):
        return True
    return os.path.exists(a) and os.path.exists(b) and os.path.samefile(a, b)


def check_outputs(inputs, outputs, force=False):
    """Validate output paths before any work is done.

    inputs:  paths that must never be overwritten (the dataset).
    outputs: {label: path} files the command will write.
    Raises InputError for an output that is an input (by path, symlink or hard link),
    that is another output, that is a directory, whose folder is missing, or that exists without force.
    """
    seen = []
    for label, path in outputs.items():
        if not path:
            continue
        for src in inputs:
            if _same(src, path):
                raise InputError('%s is the same file as the input (path, symbolic link or hard link). Refusing.' % label)
        for other_label, other in seen:
            if _same(other, path):
                raise InputError('%s and %s point to the same file. Choose two different paths.' % (label, other_label))
        if os.path.isdir(path):
            raise InputError('%s is a folder: %s' % (label, path))
        folder = os.path.dirname(os.path.abspath(path))
        if not os.path.isdir(folder):
            raise InputError('%s: folder does not exist: %s' % (label, folder))
        if os.path.lexists(path) and not force:
            raise InputError('%s exists: %s (use --force to replace it)' % (label, path))
        seen.append((label, path))


class AtomicWriter:
    """Write to a temporary file next to the target. Call commit() to move it into place; otherwise it is deleted."""

    def __init__(self, path, inputs=(), force=False, label='output', newline=None):
        check_outputs(inputs, {label: path}, force)
        self.path, self.inputs, self.force, self.label = path, tuple(inputs), force, label
        folder = os.path.dirname(os.path.abspath(path))
        fd, self.tmp = tempfile.mkstemp(prefix='.webleakaudit_', suffix='.tmp', dir=folder)
        self.f = os.fdopen(fd, 'w', encoding='utf-8')
        self.done = False

    def write(self, text):
        return self.f.write(text)

    def commit(self):
        self.f.close()
        # check again: the situation may have changed while we were working
        check_outputs(self.inputs, {self.label: self.path}, self.force)
        os.replace(self.tmp, self.path)
        self.done = True

    def abort(self):
        try:
            self.f.close()
        except OSError:
            pass
        if not self.done:
            try:
                os.unlink(self.tmp)
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            self.abort()
        elif not self.done:
            self.abort()
        return False


def write_text(path, text, inputs=(), force=False, label='output'):
    with AtomicWriter(path, inputs, force, label) as w:
        w.write(text)
        w.commit()
