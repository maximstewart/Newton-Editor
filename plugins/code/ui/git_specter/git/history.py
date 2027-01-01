# Python imports
import os
import re

from datetime import datetime

# Lib imports

# Application imports
from ..dto import Commit, History
from .text import normalize



# Note: With '-c', merges only have files that they changed themselves, as for a conflict.
LOG: list[str] = [
    "log", "--follow", "-c", "-z", "--name-status", "--no-color", "--no-show-signature",
    "--format=%x01%H%x00%h%x00%P%x00%an%x00%at%x00%B", "--"
]
# Note: Each starts with its id, so that no message can look like one.
START          = re.compile(rb"\x01(?=[0-9a-f]{40,64}\0)")



def read_history(run_git: callable, path: str, text: str) -> History:
    """ The text is the one in the editor, which doesn't have to be saved. """
    # Note: Git doesn't follow links.
    folder, name = os.path.split( os.path.realpath(path) )
    if not os.path.isdir(folder): return History(status = "Not in git")

    try:
        prefix = run_git(folder, "rev-parse", "--show-prefix")
        if prefix is None: return History(status = "Not in git")

        output  = run_git(folder, *LOG, name)
        commits = _parse_log(output or b"")
        if not commits: return History(status = "No commits yet")

        place = f"{os.fsdecode(prefix).rstrip(chr(10))}{name}"
        head  = run_git(folder, "cat-file", "blob", f"HEAD:{place}")
    except (FileNotFoundError, PermissionError):
        return History(status = "Needs git")

    if head is None or not normalize( head.decode(errors = "replace") ) == normalize(text):
        commits.insert( 0, Commit(message = "Uncommitted", is_uncommitted = True) )

    return History(folder, text, head, commits)

def _parse_log(output: bytes) -> list[Commit]:
    commits = []
    for entry in START.split(output)[1:]:
        *fields, state, files = _split_entry(entry)
        if not files: continue

        # Note: Git goes on with the file that it's a copy of, but that's another one.
        is_copy = state.startswith("C")
        commits.append( _parse_commit(fields, [ "", files[-1] ] if is_copy else files) )
        if is_copy: break

    return commits

def _split_entry(entry: bytes) -> tuple:
    """ The fields, what happened to the file, and its path, or the old and new one. """
    *fields, rest = entry.split(b"\0", 6)
    # Note: There's a line end before these, or one more NUL for merges.
    state, *files = [ part for part in rest.lstrip(b"\n").split(b"\0") if part ] or [b""]

    return *fields, state.decode(), [ os.fsdecode(path) for path in files ]

def _parse_commit(fields: list[bytes], paths: list[str]) -> Commit:
    commit_id, short_id, parents, author, time, message = fields

    return Commit(
        id       = commit_id.decode(),
        short_id = short_id.decode(),
        parent   = parents.decode().partition(" ")[0],
        author   = author.decode(errors = "replace"),
        time     = datetime.fromtimestamp( int(time) ),
        message  = message.decode(errors = "replace").strip(),
        before   = paths[0],
        after    = paths[-1]
    )
