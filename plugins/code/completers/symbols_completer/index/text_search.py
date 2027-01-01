# Python imports
import os
import subprocess

# Lib imports
import gi

from gi.repository import GLib

# Application imports



class TextSearch:
    """ Finds the files that have a word in them, in the background. """

    def __init__(self, root: str, extension: str):
        super(TextSearch, self).__init__()

        self._root: str      = root
        self._extension: str = extension


    def search(self, word: str, on_done: callable):
        """ Passes on the paths. There are none if rg is missing. """
        self._search(word, on_done)

    @daemon_threaded
    def _search(self, word: str, on_done: callable):
        GLib.idle_add( self._finish, on_done, self._find(word) )

    def _finish(self, on_done: callable, paths: set[str]) -> bool:
        on_done(paths)
        return False

    def _find(self, word: str) -> set[str]:
        try:
            result = subprocess.run(
                [
                    "rg", "--no-config", "--files-with-matches", "--null", "--word-regexp",
                    "--fixed-strings", "--glob", f"*{self._extension}", "--", word, self._root
                ],
                stdin = subprocess.DEVNULL, capture_output = True
            )
        except OSError:
            return set()

        return { os.fsdecode(path) for path in result.stdout.split(b"\0") if path }
