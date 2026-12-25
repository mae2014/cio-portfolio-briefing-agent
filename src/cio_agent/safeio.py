"""Private, crash-safe storage of the workspace (Package A: SEC-002, SEC-003).

Every product read, write and append of workspace content goes through this module, so that later protections
(Package C, encryption at rest) have one place to act. Nothing here encrypts.

Guarantees, and their limits:

* Private from creation. Files are created with ``os.open(..., 0o600)`` and folders with ``os.mkdir(..., 0o700)``:
  the umask can only remove bits, so no file is ever readable by other users, even briefly. On Windows the workspace
  root (and each restore or backup folder this module creates) gets an explicit ACL: inheritance removed, full
  control for the current user, SYSTEM and Administrators only; the files created inside inherit it.
* No link is followed inside the workspace. Each folder component below the workspace root is checked with
  ``lstat``; a symbolic link or a Windows reparse point (junction) is refused. Files are opened with ``O_NOFOLLOW``.
* All or nothing for a new review. ``publish_folder`` writes into a unique staging folder on the same file system
  (``.incoming-<name>-<random>``), syncs every file and the folder, then renames it into place under an exclusive
  lock, never over an existing folder. After a *process* crash a review is either fully listed or not listed. After a
  *power loss*, the guarantee depends on the storage honouring flushes: files and folders are fsynced (on macOS with
  ``F_FULLFSYNC``); Windows cannot sync a folder entry.
* Incomplete writes are evidence. A staging folder left by a failure or a crash is never removed automatically; it is
  reported (``incomplete``) by ``cio-control verify`` and at start-up.
"""

from __future__ import annotations

import contextlib
import errno
import os
import secrets
import stat
import subprocess
import threading
from collections.abc import Iterator
from pathlib import Path

PRIVATE_FILE = 0o600
PRIVATE_DIR = 0o700
STAGING = ".incoming-"
WINDOWS = os.name == "nt"
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
BINARY = getattr(os, "O_BINARY", 0)
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
SYSTEM_SID, ADMINS_SID = "S-1-5-18", "S-1-5-32-544"

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

_publish = threading.Lock()


class UnsafePath(OSError):
    """A path inside the workspace is a link, a reparse point or not owned as expected; nothing was written."""


# ---------- links, reparse points and containment ----------

def is_link(path: Path) -> bool:
    """A symbolic link, or on Windows any reparse point (junction, mount point)."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE)


def _below(root: Path, path: Path) -> list[Path]:
    """The components of ``path`` below ``root`` (root excluded), outermost first. Raises if ``path`` is outside."""
    rel = Path(os.path.abspath(path)).relative_to(Path(os.path.abspath(root)))
    out, cur = [], Path(os.path.abspath(root))
    for part in rel.parts:
        cur = cur / part
        out.append(cur)
    return out


def check_inside(root: Path, path: Path) -> None:
    """Refuse a path that leaves ``root`` or passes through a link or reparse point below it."""
    try:
        components = _below(root, path)
    except ValueError:
        raise UnsafePath(errno.EXDEV, "Outside the workspace", str(path)) from None
    for component in components:
        if is_link(component):
            raise UnsafePath(errno.ELOOP, "A link or reparse point inside the workspace is not followed", str(component))


# ---------- folders and files ----------

def private_root(root: Path) -> Path:
    """Create the workspace (or a backup folder) privately if it does not exist. An existing folder is not changed:
    its modes are reported by ``storage_report``. Returns the path."""
    root = Path(root)
    if is_link(root) and not root.is_dir():
        raise UnsafePath(errno.ELOOP, "The folder is a link that does not lead to a folder", str(root))
    if root.is_dir():
        return root
    root.parent.mkdir(parents=True, exist_ok=True)   # above the workspace: the user's own folders, left as they are
    try:
        os.mkdir(root, PRIVATE_DIR)
    except FileExistsError:
        if not root.is_dir():
            raise
        return root
    restrict(root)
    return root


def private_dir(root: Path, path: Path) -> Path:
    """Create ``path`` and any missing folder between ``root`` and it, each 0700 from creation. Existing folders
    are kept; links and reparse points are refused."""
    for component in _below(root, path):
        if is_link(component):
            raise UnsafePath(errno.ELOOP, "A link or reparse point inside the workspace is not followed", str(component))
        try:
            os.mkdir(component, PRIVATE_DIR)
        except FileExistsError:
            if not component.is_dir() or is_link(component):
                raise UnsafePath(errno.ENOTDIR, "Expected a folder", str(component)) from None
    return Path(path)


def _full_sync(fd: int) -> None:
    """fsync (its failure always propagates); on macOS then also ask the drive to flush its cache (F_FULLFSYNC), which
    plain fsync does not."""
    os.fsync(fd)
    if fcntl is not None and hasattr(fcntl, "F_FULLFSYNC"):
        try:
            fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
        except OSError:
            pass  # not supported by this file system: the fsync above is what it offers


def fsync_dir(path: Path) -> None:
    """Make a folder's entries durable (POSIX). Windows cannot open a folder for syncing: no-op there."""
    if WINDOWS:
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        _full_sync(fd)
    finally:
        os.close(fd)


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(fd, view)
        if written <= 0:
            raise OSError(errno.EIO, "The file could not be written completely")
        view = view[written:]


def write_private(path: Path, data: bytes | str, *, sync: bool = True) -> None:
    """Create a new file, 0600 from creation, write everything and sync it. Never replaces an existing file and
    never follows a link."""
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW | BINARY, PRIVATE_FILE)
    try:
        _write_all(fd, raw)
        if sync:
            _full_sync(fd)
    finally:
        os.close(fd)


def replace_private(path: Path, data: bytes | str) -> None:
    """Replace a file atomically: a new private file beside it, synced, then renamed over it (the folder synced too)."""
    path = Path(path)
    temp = path.with_name(f".{path.name}.{secrets.token_hex(6)}.new")
    write_private(temp, data)
    try:
        os.replace(temp, path)
    except OSError:
        temp.unlink(missing_ok=True)
        raise
    fsync_dir(path.parent)


def read_private(path: Path) -> bytes:
    """Read a whole file without following a link. The one read path that Package C will decrypt behind."""
    fd = os.open(path, os.O_RDONLY | NOFOLLOW | BINARY)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise UnsafePath(errno.EINVAL, "Not a regular file", str(path))
        chunks = []
        while chunk := os.read(fd, 1 << 20):
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def read_text(path: Path) -> str:
    """``read_private`` decoded as UTF-8."""
    return read_private(path).decode("utf-8")


def open_append(path: Path) -> int:
    """File descriptor for appending one journal line: created 0600, never through a link. The caller writes,
    syncs (``sync_fd``) and closes."""
    return os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | NOFOLLOW | BINARY, PRIVATE_FILE)


def sync_fd(fd: int) -> None:
    _full_sync(fd)


def open_private_new(path: Path):
    """A new binary file object, 0600 from creation (for writers that stream, such as the backup archive)."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW | BINARY, PRIVATE_FILE)
    return os.fdopen(fd, "wb")


# ---------- cross-process lock ----------

@contextlib.contextmanager
def exclusive(folder: Path) -> Iterator[None]:
    """One holder at a time for ``folder``: between threads, and between processes where file locks exist (POSIX
    flock on the folder). On Windows, ``publish_folder`` relies on rename refusing an existing target instead."""
    with _publish:
        if fcntl is None:
            yield
            return
        fd = os.open(folder, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)


# ---------- all-or-nothing publication of a new folder ----------

class AlreadyPublished(FileExistsError):
    """The target folder already exists; it was not touched."""


@contextlib.contextmanager
def publish_folder(root: Path, final: Path) -> Iterator[Path]:
    """Yield a new, unique, private staging folder beside ``final``. When the block ends without error, every file is
    synced, the staging folder is renamed to ``final`` (refused if ``final`` exists, whatever it holds) and the parent
    is synced. On any error the staging folder is left as it is, for diagnosis, and the error propagates."""
    parent = Path(final).parent
    private_dir(root, parent)
    if os.path.lexists(final):
        raise AlreadyPublished(errno.EEXIST, "Already exists", str(final))
    staging = parent / f"{STAGING}{Path(final).name}-{secrets.token_hex(4)}"
    os.mkdir(staging, PRIVATE_DIR)
    yield staging
    for folder, _dirs, files in os.walk(staging):
        for name in files:
            fd = os.open(Path(folder) / name, os.O_RDWR | NOFOLLOW | BINARY)   # Windows syncs only a writable handle
            try:
                _full_sync(fd)
            finally:
                os.close(fd)
        fsync_dir(Path(folder))
    with exclusive(parent):
        if os.path.lexists(final):        # checked again under the lock: a folder is never published over another
            raise AlreadyPublished(errno.EEXIST, "Already exists", str(final))
        os.rename(staging, final)         # Windows: refuses an existing target; POSIX: guarded by the lock above
    fsync_dir(parent)


def incomplete(root: Path) -> list[dict]:
    """Staging folders left by an interrupted save, with their size and time. Reading only; nothing is removed."""
    out = []
    reviews = Path(root) / "reviews"
    for folder in sorted(reviews.glob(STAGING + "*")) if reviews.is_dir() else []:
        if is_link(folder) or not folder.is_dir():
            continue
        size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file() and not p.is_symlink())
        out.append({"path": folder.relative_to(root).as_posix(), "bytes": size, "modified": folder.stat().st_mtime})
    return out


# ---------- permissions: report and repair ----------

def _walk(root: Path) -> Iterator[Path]:
    """The workspace and everything below it, without following links (a link is yielded, never entered)."""
    yield root
    for folder, dirs, files in os.walk(root, followlinks=False):
        for name in [*dirs, *files]:
            yield Path(folder) / name


def loose_modes(root: Path) -> list[str]:
    """POSIX: paths of the workspace with any group or other permission bit, relative to the root."""
    if WINDOWS or not Path(root).is_dir():
        return []
    out = []
    for path in _walk(Path(root)):
        st = os.lstat(path)
        if not stat.S_ISLNK(st.st_mode) and stat.S_IMODE(st.st_mode) & 0o077:
            out.append(path.relative_to(root).as_posix() or ".")
    return out


def parent_trust(root: Path) -> list[str]:
    """POSIX: problems with the folders above the workspace: one writable by other users without the sticky bit could
    have the workspace renamed or replaced. Reported only."""
    if WINDOWS:
        return []
    out = []
    for folder in [Path(root).resolve().parent, *Path(root).resolve().parent.parents]:
        try:
            st = os.stat(folder)
        except OSError:
            continue
        if st.st_mode & 0o002 and not st.st_mode & stat.S_ISVTX:
            out.append(f"{folder} is writable by other users")
    return out


def fix_permissions(root: Path) -> list[str]:
    """Make the workspace private: POSIX chmod 0600/0700 of each file and folder inside it (links are never followed
    and nothing outside the workspace is touched); Windows: the private ACL on the root, inherited below. Returns one
    line per change. Nothing is deleted."""
    root = Path(root)
    if not root.is_dir() or is_link(root):
        return []
    if WINDOWS:
        return [f"{root}: access limited to this user, SYSTEM and Administrators"] if restrict(root, force=True) else []
    changes = []
    top = os.path.realpath(root)
    for path in _walk(root):
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode) or not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
            continue
        real = os.path.realpath(path)
        if real != top and not real.startswith(top + os.sep):
            continue
        want = PRIVATE_DIR if stat.S_ISDIR(st.st_mode) else PRIVATE_FILE
        have = stat.S_IMODE(st.st_mode)
        if have & 0o077:
            os.chmod(path, have & ~0o077 | (want & 0o700))
            changes.append(f"{path.relative_to(root).as_posix() or '.'}: {oct(have)} -> {oct(have & ~0o077 | (want & 0o700))}")
    return changes


def storage_report(root: Path) -> dict:
    """What `cio-control verify` and start-up print about storage. Reading only."""
    root = Path(root)
    return {"loose": loose_modes(root), "incomplete": incomplete(root), "parents": parent_trust(root),
            "acl": acl_problems(root)}


# ---------- Windows ACL ----------

def _system_tool(*parts: str) -> str:
    """Absolute path of a Windows system tool: never resolved through PATH."""
    return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", *parts)


def _run(args: list[str], **kw) -> str:
    # PowerShell 7 sets PSModulePath for its children; Windows PowerShell 5.1 then cannot load Get-Acl's module.
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    env.update(kw.pop("env", {}))
    return subprocess.run(args, capture_output=True, text=True, check=True, env=env, **kw).stdout


def _current_sid() -> str:
    out = _run([_system_tool("whoami.exe"), "/user", "/fo", "csv", "/nh"])
    return out.strip().rsplit(",", 1)[-1].strip().strip('"')


def restrict(path: Path, force: bool = False) -> bool:
    """Windows only: replace the folder's ACL by full control for this user, SYSTEM and Administrators, inherited by
    everything created inside; inherited entries from above are removed. Returns True when applied."""
    if not WINDOWS:
        return False
    sid = _current_sid()
    grants = [f"*{s}:(OI)(CI)F" for s in (sid, SYSTEM_SID, ADMINS_SID)]
    allowed = {sid, SYSTEM_SID, ADMINS_SID}
    icacls = _system_tool("icacls.exe")
    try:
        _run([icacls, str(path), "/inheritance:r", "/grant:r", *grants])
        # /grant:r leaves other explicit entries (OWNER RIGHTS S-1-3-4 was observed on CI): remove each, then re-read
        for other in {s for s, _kind in acl_entries(path)} - allowed:
            _run([icacls, str(path), "/remove", f"*{other}"])
        left = {s for s, _kind in acl_entries(path)} - allowed
    except (OSError, subprocess.CalledProcessError) as exc:
        raise OSError(errno.EACCES, f"The private access rights could not be set ({type(exc).__name__})", str(path)) from None
    if left:
        raise OSError(errno.EACCES, f"Access beyond this user remains: {', '.join(sorted(left))}", str(path))
    return True


def acl_entries(path: Path) -> list[tuple[str, str]]:
    """Windows only: (SID, Allow|Deny) of each access entry of ``path``, read with Get-Acl (SIDs: locale-independent)."""
    script = ("(Get-Acl -LiteralPath $env:CIO_ACL_PATH).Access | ForEach-Object { "
              "$_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value + '|' + $_.AccessControlType }")
    out = _run([_system_tool("WindowsPowerShell", "v1.0", "powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", script],
               env={"CIO_ACL_PATH": str(path)})
    return [tuple(line.strip().split("|", 1)) for line in out.splitlines() if "|" in line]


def acl_problems(root: Path) -> list[str]:
    """Windows only: access granted to anyone beyond this user, SYSTEM and Administrators on the workspace root."""
    if not WINDOWS or not Path(root).is_dir():
        return []
    try:
        allowed = {_current_sid(), SYSTEM_SID, ADMINS_SID}
        entries = acl_entries(root)
    except (OSError, subprocess.CalledProcessError) as exc:   # reported, never fatal: verify must still run
        return [f"{root}: its access rights could not be read ({type(exc).__name__}); check them with icacls"]
    if not entries:
        return [f"{root}: no access entry could be read; check it with icacls"]
    return [f"{root} grants access to {sid}" for sid, kind in entries if kind == "Allow" and sid not in allowed]
