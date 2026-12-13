"""Cooperative, non-blocking local filesystem locks for database lifetimes."""
from contextlib import contextmanager
import os
from pathlib import Path
from stat import S_ISREG

from app.schema import SchemaError


class MaintenanceError(SchemaError):
    pass


def regular(path):
    info = path.lstat()
    if not S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise MaintenanceError(f"Use a regular file without links: {path}")
    return info


def control_dir(database):
    root = database.with_name(database.name + ".maintenance")
    root.mkdir(mode=0o700, exist_ok=True)
    if root.resolve() != root:
        raise MaintenanceError(f"Unsafe maintenance directory: {root}")
    return root


@contextmanager
def lock(path, *, shared=False):
    # Separate open file descriptions conflict even within a single process.
    # Closing the handle releases the lock, including on abnormal termination.
    with path.open("a+b") as stream:
        regular(path)
        try:
            if os.name == "nt":
                import ctypes
                import msvcrt
                from ctypes import wintypes

                # Synchronous handle, zero offset. OVERLAPPED is 3 pointer-sized
                # fields plus two DWORDs, with a zero event handle.
                overlap = ctypes.create_string_buffer(3 * ctypes.sizeof(ctypes.c_void_p) + 8)
                handle = wintypes.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
                flags = 1 if shared else 3  # FAIL_IMMEDIATELY, optionally EXCLUSIVE
                if not ctypes.windll.kernel32.LockFileEx(handle, flags, 0, 1, 0, overlap):
                    raise ctypes.WinError()
            else:
                import fcntl
                mode = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
                fcntl.flock(stream, mode | fcntl.LOCK_NB)
        except OSError as exc:
            raise MaintenanceError("Database busy. Close other instances and retry.") from exc
        yield


def check_startup(root):
    marker = root / "restore.json"
    # Never follow paths in a possibly corrupted or edited recovery record.
    try:
        marker.lstat()
    except FileNotFoundError:
        return
    raise MaintenanceError(
        f"Interrupted restore. Keep all database files and sidecars. Do not reopen or migrate. "
        f"Have an administrator verify isolated copies and the pre-restore backup in {root} "
        f"before clearing {marker}. See docs/phase1c/BACKUP_RESTORE.md.")


CANDIDATE_HOLD = "candidate-v8.json"


DEFAULT_DATABASE = Path(__file__).resolve().parent.parent / "data" / "compta_scf.db"


def startup_pin(database):
    # The desktop route must survive even replacement of the whole data directory.
    if database == DEFAULT_DATABASE:
        return database.parent.parent / ".comptascf-security.json"
    return database.with_name(database.name + ".security.json")


def present(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def reject_candidate(root):
    database = root.with_name(root.name.removesuffix(".maintenance"))
    if present(root / CANDIDATE_HOLD) or present(startup_pin(database)):
        raise MaintenanceError("Schema v8 development hold. Accounting and replacement are blocked.")


@contextmanager
def database_session(path):
    path = Path(path).resolve()
    root = control_dir(path)
    with lock(root / "users.lock", shared=True):
        check_startup(root)
        reject_candidate(root)
        if path.exists():
            regular(path)
        yield
