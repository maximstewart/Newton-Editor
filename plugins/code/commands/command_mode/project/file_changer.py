# Python imports
import os
import shutil
import tempfile

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import ChangeResult, FileChange
from ..utils.buffer_edits import apply_edits, get_text, is_editable



class FileChanger:
    """
        Replaces text in files. Ones that are open get changed in the editor, and are
        saved unless they already had changes that weren't.
    """

    def __init__(self):
        super(FileChanger, self).__init__()

        self._get_files: callable = None
        self.is_busy: bool        = False


    def set_callback(self, get_files: callable):
        """ 'get_files' returns the files that are open. """
        self._get_files = get_files

    def get_opened(self) -> dict:
        """ The files that are open, by where they really are. """
        return {
            os.path.realpath(file.fpath): file
            for file in self._get_files() if os.path.isabs(file.fpath)
        }

    def change(self, changes: list[FileChange], on_done: callable):
        """ 'on_done' gets a 'ChangeResult'. """
        self.is_busy = True
        opened       = self.get_opened()
        result       = ChangeResult()
        closed       = []

        for change in changes:
            if not change.path in opened:
                closed.append(change)
                continue

            result.add( change, self._change_opened(opened[change.path], change) )

        self._change_closed(closed, result, on_done)

    def _change_opened(self, file, change: FileChange) -> str:
        """ Returns why it couldn't be changed, or an empty text. """
        buffer     = file.buffer
        is_unsaved = buffer.get_modified()

        if not get_text(buffer) == change.text: return "it was changed meanwhile"
        if not is_editable(buffer):             return "it's read-only"

        if not is_unsaved:
            reason = self._check(change)
            if reason: return reason

        # Note: Not saved then, so that the file itself stays whole.
        if not apply_edits(buffer, change.edits):
            return "changing it in the editor failed, undo there takes it back"

        if is_unsaved: return ""

        try:
            file.save()
        except (OSError, UnicodeEncodeError, GLib.Error) as e:
            return f"it was changed, but couldn't be saved: {e}"

        return ""

    @daemon_threaded
    def _change_closed(self, changes: list[FileChange], result: ChangeResult, on_done: callable):
        for change in changes:
            result.add( change, self._check(change) or self._write(change) )

        GLib.idle_add(self._finish, result, on_done)

    def _finish(self, result: ChangeResult, on_done: callable) -> bool:
        self.is_busy = False
        on_done(result)

        return False

    def _check(self, change: FileChange) -> str:
        try:
            with open(change.path, "rb") as file:
                if not file.read() == change.text.encode(): return "it was changed meanwhile"
        except OSError as e:
            return e.strerror or str(e)

        return "" if os.access(change.path, os.W_OK) else "it's read-only"

    def _write(self, change: FileChange) -> str:
        data = change.get_new_text().encode()

        try:
            # Note: Another file in its place would lose its owner, or its other links.
            stat = os.stat(change.path)
            if stat.st_nlink > 1 or not stat.st_uid == os.geteuid():
                with open(change.path, "wb") as file: file.write(data)
                return ""

            self._replace(change.path, data)
        except OSError as e:
            return e.strerror or str(e)

        return ""

    def _replace(self, path: str, data: bytes):
        """ In one go, so that a crash can't leave half a file. """
        handle, temp_path = tempfile.mkstemp( dir = os.path.dirname(path) )

        try:
            with open(handle, "wb") as file: file.write(data)

            shutil.copymode(path, temp_path)
            os.replace(temp_path, path)
        except OSError:
            os.unlink(temp_path)
            raise
