# Python imports
import os
import subprocess

# Lib imports
import gi

from gi.repository import GLib

# Application imports



MAX_FILES: int = 20000
# Note: Generated and packed files, which would take long to read.
MAX_SIZE: int  = 1024 * 1024
# Note: Without a project it could be a folder with everything in it.
MAX_DEPTH: int = 2



class FileList:
    """ Finds a project's files in the background, except for those that git ignores. """

    def __init__(self, root: str, is_project: bool, extension: str):
        super(FileList, self).__init__()

        self._is_searching: bool = False
        self._command: list[str] = [
            "rg", "--no-config", "--files", "--null", "--glob", f"*{extension}"
        ]
        if not is_project: self._command += ["--max-depth", str(MAX_DEPTH)]
        self._command.append(root)


    def is_searching(self) -> bool:
        return self._is_searching

    def search(self, on_done: callable):
        """ Passes on when each file was changed, by its path. It's None if rg is missing. """
        if self._is_searching: return

        self._is_searching = True
        self._search(on_done)

    @daemon_threaded
    def _search(self, on_done: callable):
        GLib.idle_add( self._finish, on_done, self._find() )

    def _finish(self, on_done: callable, files: dict[str, int] | None) -> bool:
        self._is_searching = False
        on_done(files)

        return False

    def _find(self) -> dict[str, int] | None:
        try:
            result = subprocess.run(
                self._command, stdin = subprocess.DEVNULL, capture_output = True
            )
        except OSError:
            return None

        files = {}
        for path in result.stdout.split(b"\0")[:MAX_FILES]:
            if not path: continue

            path = os.fsdecode(path)
            try:
                info = os.stat(path)
            except OSError:
                continue

            if info.st_size <= MAX_SIZE: files[path] = info.st_mtime_ns

        return files
