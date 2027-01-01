# Python imports
import os
import re
import subprocess

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import BlameResult
from .blame_parser import add_messages, parse_blame



# Note: Without the option it could get in the way of git commands of the user.
GIT: list[str]   = ["git", "--no-optional-locks"]
BLAME: list[str] = [*GIT, "blame", "--porcelain", "--contents", "-", "--"]
LOG: list[str]   = [
    *GIT, "log", "--no-walk", "--stdin", "--no-show-signature", "-z", "--format=%H%n%B"
]
# Note: Gtk starts a new line at these too, but git doesn't.
LINE_ENDS        = re.compile("\r(?!\n)|\u2029")



class GitReader:
    """ Asks git once who wrote the lines of a text, which doesn't have to be saved. """

    def __init__(self, path: str, text: str):
        super(GitReader, self).__init__()

        # Note: Git doesn't follow links.
        self._path: str                 = os.path.realpath(path)
        self._text: str                 = text
        self._process: subprocess.Popen = None
        self._is_stopped: bool          = False


    @daemon_threaded
    def start(self, on_done: callable):
        """ 'on_done' gets a 'BlameResult', unless it got stopped. """
        result = self._read()
        GLib.idle_add(self._finish, on_done, result)

    def stop(self):
        self._is_stopped = True
        if self._process: self._process.kill()

    def _finish(self, on_done: callable, result: BlameResult) -> bool:
        if not self._is_stopped: on_done(result)
        return False

    def _read(self) -> BlameResult:
        folder, name = os.path.split(self._path)
        if not os.path.isdir(folder): return BlameResult(status = "Not in git")

        text = LINE_ENDS.sub("\n", self._text).encode(errors = "replace")
        try:
            output = self._run([*BLAME, name], text)
        except (FileNotFoundError, PermissionError):
            return BlameResult(status = "Needs git")

        if output is None: return BlameResult(status = "Not in git")

        lines   = parse_blame(output)
        commits = list( { line.commit.id: line.commit for line in lines if line }.values() )
        if not commits: return BlameResult(status = "Nothing committed")

        ids = "\n".join(commit.id for commit in commits)
        add_messages( commits, self._run(LOG, ids.encode()) or b"" )

        return BlameResult(lines)

    def _run(self, command: list[str], text: bytes) -> bytes:
        """ Returns None if it failed. """
        self._process = subprocess.Popen(
            command,
            cwd    = os.path.dirname(self._path),
            stdin  = subprocess.PIPE,
            stdout = subprocess.PIPE,
            stderr = subprocess.PIPE
        )
        # Note: It could have been too early for killing it.
        if self._is_stopped: self._process.kill()

        output, error = self._process.communicate(text)
        if not self._process.returncode: return output

        if not self._is_stopped:
            logger.debug( f"Git Blame: {error.decode(errors = 'replace').strip()}" )

        return None
