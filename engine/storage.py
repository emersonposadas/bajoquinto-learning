"""Private atomic records; a project lock serializes setup and evaluation."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
from contextlib import contextmanager
import fcntl


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def atomic(path, value):
    path = Path(path)
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.pending-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read(path):
    value = json.loads(Path(path).read_text())
    if value.get('schema_version') != 1:
        raise ValueError('Versión de datos no compatible; conserva el archivo para migrarlo.')
    return value


@contextmanager
def locked(project):
    project.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (project / '.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Ya hay otra operación en esta calibración.') from None
        yield
