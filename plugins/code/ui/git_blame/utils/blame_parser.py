# Python imports
import re

from datetime import datetime

# Lib imports

# Application imports
from ..dto import Commit



# Note: The commit, then the line in it, and the line in the file.
HEADER      = re.compile(r"(?P<id>[0-9a-f]{40,64}) \d+ \d+")
# Note: Those that aren't committed have only zeros.
UNCOMMITTED = re.compile(r"0+")



def parse_blame(output: bytes) -> list[Commit]:
    """ Takes what 'git blame --porcelain' says. Uncommitted lines are None. """
    commits = {}
    lines   = []
    commit  = None

    for line in output.split(b"\n"):
        # Note: The text of the line, which comes after all there is about it.
        if line.startswith(b"\t"):
            lines.append(None if UNCOMMITTED.fullmatch(commit.id) else commit)
            continue

        text  = line.decode(errors = "replace")
        match = HEADER.match(text)
        if match:
            commit = commits.setdefault( match["id"], Commit(match["id"]) )
            continue

        # Note: Only there the first time that a commit comes up.
        key, _, value = text.partition(" ")
        match key:
            case "author":
                commit.author = value
            case "author-time":
                commit.time = datetime.fromtimestamp( int(value) )

    return lines

def add_messages(commits: list[Commit], output: bytes):
    """ Takes an id, a line end, and the message for each, with a NUL after it. """
    messages = {}
    for entry in output.decode(errors = "replace").split("\0"):
        commit_id, _, message = entry.partition("\n")
        messages[commit_id]   = message.strip()

    for commit in commits:
        commit.message = messages.get(commit.id, "")
