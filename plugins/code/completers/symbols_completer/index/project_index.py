# Python imports
import os
import time

from pathlib import Path

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import ClassInfo, FileSymbols
from ..readers import Reader, ReaderException
from .file_list import FileList



# Note: In seconds. How long to read at a time, so that it doesn't get in the way.
READ_TIME: float      = 0.004
# Note: Going back and forth between views shouldn't look at all files each time.
REFRESH_DELAY: float  = 2



class ProjectIndex:
    """ What the files of a project define, for one language. """

    def __init__(self, root: str, reader: Reader, file_list: FileList):
        super(ProjectIndex, self).__init__()

        self.root: str                       = root
        self.reader: Reader                  = reader

        self._file_list: FileList            = file_list
        self._files: dict[str, FileSymbols]  = {}
        self._times: dict[str, int]          = {}
        self._queue: dict[str, int]          = {}
        self._idle_id: int                   = None
        self._refreshed_at: float            = None
        self._is_closed: bool                = False
        self._on_problem: callable           = None

        # Note: Made from the files once they're needed.
        self._classes: dict[str, list[ClassInfo]] = None
        self._folders: set[str]                   = None


    def set_problem_callback(self, on_problem: callable):
        """ Gets why files can't be found or read. """
        self._on_problem = on_problem

    def refresh(self):
        """ Reads what has changed since the last time. """
        now = time.monotonic()
        if self._refreshed_at and now - self._refreshed_at < REFRESH_DELAY: return

        self._refreshed_at = now
        self._file_list.search(self._on_listed)

    def read_again(self, path: str):
        """ After it was saved. """
        try:
            self._queue[path] = os.stat(path).st_mtime_ns
        except OSError:
            return

        self._start_reading()

    def close(self):
        self._is_closed = True
        if self._idle_id: GLib.source_remove(self._idle_id)
        self._idle_id   = None

    def is_reading(self) -> bool:
        return bool(self._queue)

    def get_files(self) -> list[FileSymbols]:
        return list( self._files.values() )

    def get_file(self, path: str) -> FileSymbols:
        return self._files.get(path)

    def get_classes(self, name: str) -> list[ClassInfo]:
        """ There can be more than one, in different files. """
        if self._classes is None:
            self._classes = {}
            for file in self._files.values():
                for info in file.classes: self._classes.setdefault(info.name, []).append(info)

        return self._classes.get(name, [])

    def has_module(self, name: str) -> bool:
        """ If a file or folder of the project is called like that. """
        if self._folders is None:
            self._folders = set()
            for path in self._files:
                relative = Path( os.path.relpath(path, self.root) )
                self._folders.update( relative.with_suffix("").parts )

        return name in self._folders

    def _on_listed(self, files: dict[str, int] | None):
        if self._is_closed: return
        if files is None:
            self._on_problem("ripgrep (rg) isn't installed")
            return

        for path in self._files.keys() - files.keys():
            self._files.pop(path)
            self._times.pop(path, None)
            self._forget_names()

        for path, changed_at in files.items():
            if not self._times.get(path) == changed_at: self._queue[path] = changed_at

        self._start_reading()

    def _start_reading(self):
        if self._idle_id or not self._queue: return
        self._idle_id = GLib.idle_add( self._read_some, priority = GLib.PRIORITY_LOW )

    def _read_some(self) -> bool:
        end = time.monotonic() + READ_TIME

        while self._queue and time.monotonic() < end:
            path, changed_at = self._queue.popitem()
            try:
                self._read(path)
            except ReaderException as e:
                self._queue.clear()
                self._on_problem( str(e) )
                break

            self._times[path] = changed_at

        if self._queue: return True

        self._idle_id = None
        return False

    def _read(self, path: str):
        try:
            text = Path(path).read_text(encoding = "UTF-8", errors = "replace")
        except OSError as e:
            logger.debug(f"Couldn't read the symbols of '{path}': {repr(e)}")
            return

        self._files[path] = self.reader.read(path, text)
        self._forget_names()

    def _forget_names(self):
        self._classes = None
        self._folders = None
