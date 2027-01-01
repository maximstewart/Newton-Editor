# Python imports

# Lib imports

# Application imports
from ..dto import Commit, Diff, History
from .diff import compare
from .text import normalize



MAX_SIZE: int = 2 * 1024 * 1024



def read_diff(run_git: callable, history: History, commit: Commit) -> Diff:
    """ Of the file before the commit, and after it. """
    def read(commit_id: str, path: str) -> bytes:
        # Note: It's not there if the commit added or removed the file.
        if not commit_id or not path: return b""
        return run_git(history.folder, "cat-file", "blob", f"{commit_id}:{path}") or b""

    try:
        if commit.is_uncommitted:
            sides = [ history.head or b"", history.text.encode(errors = "replace") ]
        else:
            sides = [ read(commit.parent, commit.before), read(commit.id, commit.after) ]

        if any( b"\0" in side for side in sides ):       return Diff(status = "Not a text file")
        if any( len(side) > MAX_SIZE for side in sides ): return Diff(status = "Too big to show")

        return compare(
            run_git, *[ normalize( side.decode(errors = "replace") ) for side in sides ]
        )
    except (FileNotFoundError, PermissionError):
        return Diff(status = "Needs git")
