# Python imports
import os

# Lib imports
import gi

from gi.repository import Gdk
from gi.repository import Gio
from gi.repository import GLib

# Application imports
from core.widgets.code.command_system.command_helpers import set_language_and_style
from libs.event_factory import Event_Factory

from ..dto import ModeRequest
from ..utils import FileOpener
from ..utils.buffer_edits import move_to_line



class Edit:
    """ Opens a file, or starts a new one. Without a path it reloads the current one. """

    def __init__(self, file_opener: FileOpener, get_root: callable):
        super(Edit, self).__init__()

        self._file_opener: FileOpener = file_opener
        self._get_root: callable      = get_root


    def run(self, request: ModeRequest):
        if request.args in ["", "!"]:
            self._reload(request)
            return

        path = os.path.expanduser(request.args)
        root = self._get_root()
        if not os.path.isabs(path) and not root:
            request.fail("No folder to start from, save the file first or use a full path")
            return

        path = os.path.normpath( os.path.join(root, path) )

        if self._file_opener.get_buffer({ "path": path }):
            self._file_opener.open({ "path": path })
        elif os.path.isdir(path):
            request.fail(f"It's a folder: {path}")
        elif not os.path.lexists(path):
            self._create(request, path)
        elif not os.path.isfile(path) or not os.access(path, os.R_OK):
            request.fail(f"Couldn't open: {path}")
        else:
            self._file_opener.open({ "path": path })

    def _create(self, request: ModeRequest, path: str):
        """ It's only on disk once it gets saved. """
        view       = request.view
        gfile      = Gio.File.new_for_path(path)
        file       = view.command.new_file(view)
        # Note: Saving would ask for a name otherwise.
        file.ftype = file._get_type_by_name(gfile)

        file.set_path(gfile)
        set_language_and_style(view, file)
        file.emit( Event_Factory.create_event("loaded_new_file", file = file) )

        view.set_buffer(file.buffer)
        view.emit( "focus-in-event", Gdk.Event() )

        request.show(f"New file: {path}")
        if not os.path.isdir( os.path.dirname(path) ):
            request.fail("Its folder doesn't exist, so it can't be saved yet")

    def _reload(self, request: ModeRequest):
        file = request.view.command.get_file(request.view)
        if not os.path.isabs(file.fpath):
            request.fail("The file has no name yet")
            return

        if file.buffer.get_modified() and not request.args:
            request.fail("There are unsaved changes. ':e!' drops them")
            return

        buffer = file.buffer
        line   = buffer.get_iter_at_mark( buffer.get_insert() ).get_line()

        try:
            file.reload()
        except (OSError, UnicodeDecodeError, GLib.Error) as e:
            request.fail(f"Couldn't reload '{file.fname}': {e}")
            return

        # Note: Reloading queues going to the start, so we must queue after it.
        GLib.idle_add(self._move_back, request.view, buffer, line)
        request.show(f"Reloaded '{file.fpath}'")

    def _move_back(self, view, buffer, line: int) -> bool:
        if view.get_buffer() == buffer: move_to_line(view, line)
        return False
