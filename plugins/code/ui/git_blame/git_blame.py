# Python imports

# Lib imports
import gi
gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from libs.dto.states import SourceViewStates

from .dto import Commit
from .file_blame import FileBlame
from .widgets import BlameColumn



# Note: Line numbers are at -30.
COLUMN_POSITION: int = -40



class GitBlame:
    """ Shows who wrote the lines of the files that it was turned on for. """

    def __init__(self):
        super(GitBlame, self).__init__()

        # Note: By their buffer, as that's what views have.
        self._blames: dict   = {}
        self._columns: dict  = {}
        self._handlers: dict = {}
        self._on_open        = None


    def set_callback(self, on_open: callable):
        """ For double clicks. Gets the view and the 'BlameLine'. """
        self._on_open = on_open

    def toggle(self, view):
        # Note: Such as the one of a dialog, which doesn't show files.
        if self._is_without_files(view): return

        self.add_view(view)

        buffer = view.get_buffer()
        if buffer in self._blames:
            self.remove_file(buffer)
            return

        file = view.command.get_file(view)
        if not file: return

        blame = FileBlame(file)
        blame.set_callback(self._show)
        self._blames[buffer] = blame
        blame.update()

    def update(self, buffer):
        """ Does nothing if it isn't turned on for it. """
        if buffer in self._blames: self._blames[buffer].update()

    def remove_file(self, buffer):
        blame = self._blames.pop(buffer, None)
        if not blame: return

        blame.tear_down()
        self._show(buffer)

    def add_view(self, view):
        if self._is_without_files(view) or view in self._columns: return

        column = BlameColumn()
        column.set_callbacks(self._copy_id, self._on_open)
        view.get_gutter(Gtk.TextWindowType.LEFT).insert(column, COLUMN_POSITION)

        self._columns[view]  = column
        self._handlers[view] = [
            view.connect("notify::buffer", self._on_buffer_set),
            # Note: The font could have another size now.
            view.connect("style-updated", lambda view: column.fit_to_text())
        ]
        self._show_in(view)

    def remove_view(self, view):
        column = self._columns.pop(view, None)
        if not column: return

        for handler_id in self._handlers.pop(view): view.disconnect(handler_id)
        view.get_gutter(Gtk.TextWindowType.LEFT).remove(column)

    def tear_down(self):
        for buffer in list(self._blames): self.remove_file(buffer)
        for view in list(self._columns):  self.remove_view(view)

    def _is_without_files(self, view) -> bool:
        return view.state in [SourceViewStates.INDEPENDENT, SourceViewStates.READONLY]

    def _on_buffer_set(self, view, param):
        self._show_in(view)

    def _show(self, buffer):
        for view in self._columns:
            if view.get_buffer() == buffer: self._show_in(view)

    def _show_in(self, view):
        blame = self._blames.get( view.get_buffer() )
        self._columns[view].show_result(blame.result if blame else None)

    def _copy_id(self, commit: Commit):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(commit.id, -1)
