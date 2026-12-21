"""utils.safe_paths - does this file really live where its path says?
(2026-12-12)

Windows can make one folder appear inside another: junctions (npm, pnpm and
some installers create them) and symbolic links. os.walk() follows junctions
and os.path.islink() does not see them, so a plain walk of a temporary folder
can end up listing files that live somewhere else. Everything that lists files
for deleting goes through here.

Cloud folders (OneDrive) are reparse points too, but they do not lead anywhere
else: Windows marks the ones that stand for another place with the
"name surrogate" bit, and only those count as links.
"""
from __future__ import annotations

import os

_REPARSE = 0x400                     # FILE_ATTRIBUTE_REPARSE_POINT
_SURROGATE = 0x20000000              # IsReparseTagNameSurrogate


def stat_is_link(st) -> bool:
    """True when an lstat result stands for another place."""
    if not getattr(st, "st_file_attributes", 0) & _REPARSE:
        import stat as _s
        return _s.S_ISLNK(getattr(st, "st_mode", 0))
    tag = getattr(st, "st_reparse_tag", 0)
    return bool(tag & _SURROGATE) or tag == 0      # an unknown tag: do not enter


def is_link(path: str) -> bool:
    """Junction, symbolic link or volume mounted as a folder. When Windows
    does not answer, the answer is yes: such a path is left alone."""
    try:
        return stat_is_link(os.lstat(path))
    except OSError:
        return True


def walk(folder: str):
    """(root, names) like os.walk, never through a link. The folder itself is
    entered even when it is a link: the caller decides about that one."""
    todo = [folder]
    while todo:
        root = todo.pop()
        names, dirs = [], []
        try:
            with os.scandir(root) as it:
                for e in it:
                    try:
                        st = e.stat(follow_symlinks=False)
                        if stat_is_link(st):
                            continue
                        (dirs if e.is_dir(follow_symlinks=False) else names).append(e.name)
                    except OSError:
                        continue
        except OSError:
            continue
        yield root, names
        todo.extend(os.path.join(root, d) for d in reversed(dirs))


def norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


def real(path: str) -> str:
    """The real place of a path, "" when Windows does not know it."""
    try:
        return norm(os.path.realpath(path, strict=True))
    except (OSError, ValueError):
        return ""


def inside(path: str, folder: str) -> bool:
    """Both already normalised. A folder is inside itself."""
    return bool(path and folder) and (path == folder or path.startswith(folder.rstrip(os.sep) + os.sep))


def holds_user_or_system(folder: str) -> bool:
    """True for a place too wide to clean: a whole drive, or a folder that
    holds the user's profile, Windows or the installed programs. A TEMP
    variable set to "D:\\" or to the profile must never become a cleaning
    target."""
    f = real(folder)
    if not f:
        return True
    if os.path.dirname(f) == f:
        return True
    env = os.environ.get
    for p in (os.path.expanduser("~"), env("USERPROFILE"), env("LOCALAPPDATA"), env("APPDATA"),
              env("WINDIR"), env("ProgramFiles"), env("ProgramFiles(x86)"), env("PROGRAMDATA")):
        if p and inside(real(p), f):
            return True
    return False
