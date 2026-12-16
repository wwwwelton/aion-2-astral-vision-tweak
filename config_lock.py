"""Bloqueio de pasta entre processos, reentrante na mesma thread; liberado pelo SO no crash."""
import errno
import functools
import os
import threading
from contextlib import contextmanager
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

_registry = threading.Lock()
_mutexes = {}
_active = {}


@contextmanager
def lock(engine: Path):
    folder = engine.parent.resolve()
    key = os.path.normcase(str(folder))
    with _registry:
        mutex = _mutexes.setdefault(key, threading.RLock())
    if not mutex.acquire(blocking=False):
        raise OSError(errno.EBUSY, "Outra operação Astral Vision está usando esta pasta.")
    handle = None
    acquired = False
    try:
        if key not in _active:
            path = folder / ".astralvision.lock"
            if path.is_symlink():
                raise OSError("Arquivo de bloqueio não pode ser um link simbólico.")
            flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
            handle = os.open(path, flags, 0o600)
            if not os.path.isfile(path) or os.fstat(handle).st_nlink != 1:
                raise OSError("Arquivo de bloqueio inválido.")
            try:
                if os.name == "nt":
                    os.lseek(handle, 0, os.SEEK_SET)
                    msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise OSError(errno.EBUSY, "Outra instância Astral Vision está usando esta pasta.") from error
            acquired = True
            _active[key] = handle
        yield
    finally:
        try:
            if acquired:
                try:
                    if os.name == "nt":
                        os.lseek(handle, 0, os.SEEK_SET)
                        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
                    else:
                        fcntl.flock(handle, fcntl.LOCK_UN)
                finally:
                    del _active[key]
        finally:
            if handle is not None:
                os.close(handle)
            mutex.release()


def serialized(function):
    @functools.wraps(function)
    def guarded(target, *args, **kwargs):
        engine = target if isinstance(target, Path) else target.ini
        with lock(engine):
            return function(target, *args, **kwargs)
    return guarded
