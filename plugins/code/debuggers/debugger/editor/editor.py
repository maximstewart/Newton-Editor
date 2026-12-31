# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from libs.dto.states import SourceViewStates

from ..dto import Frame, Variable
from ..widgets.breakpoint_column import BreakpointColumn
from .execution_line import ExecutionLine
from .inline_values import InlineValues



# Note: Line numbers are at -30, and the arrows for folding at 0.
COLUMN_POSITION: int = -10



class Editor:
    """ Everything that's shown in the source views. """

    def __init__(self):
        super(Editor, self).__init__()

        self.execution_line: ExecutionLine = ExecutionLine()
        self.inline_values: InlineValues   = InlineValues()

        self._columns: dict                = {}
        self._get_breakpoint: callable     = None
        self._on_click: callable           = None
        self._on_edit: callable            = None


    def set_callbacks(self, get_breakpoint: callable, on_click: callable, on_edit: callable):
        """
            The first two get a buffer and line. 'on_edit' gets the view, where
            in it the breakpoint is, and the breakpoint.
        """
        self._get_breakpoint = get_breakpoint
        self._on_click       = on_click
        self._on_edit        = on_edit

    def add_view(self, view):
        # Note: Such as the one of a dialog, which doesn't show files.
        if view.state in [SourceViewStates.INDEPENDENT, SourceViewStates.READONLY]: return
        if view in self._columns: return

        column = BreakpointColumn()
        column.set_callbacks(
            self._get_breakpoint, self.execution_line.is_at, self._on_click
        )
        column.set_edit_callback(self._on_edit)

        view.get_gutter(Gtk.TextWindowType.LEFT).insert(column, COLUMN_POSITION)
        self.execution_line.setup_view(view)
        self.inline_values.add_view(view)
        self._columns[view] = column

    def remove_view(self, view):
        column = self._columns.pop(view, None)
        if not column: return

        view.get_gutter(Gtk.TextWindowType.LEFT).remove(column)
        self.inline_values.remove_view(view)

    def tear_down(self):
        self.clear()

        for view in list(self._columns):
            self.remove_view(view)

    def redraw(self):
        for column in self._columns.values():
            column.queue_draw()

    def show_line(self, buffer, line: int):
        self.execution_line.show(buffer, line)
        self.redraw()

    def show_values(self, buffer, frame: Frame, variables: list[Variable]):
        self.inline_values.show(buffer, frame, variables)

    def clear(self):
        self.execution_line.clear()
        self.inline_values.clear()
        self.redraw()

    def get_clicked_line(self, view) -> int:
        """ Of the click that's being handled, or else of the cursor. """
        eve    = Gtk.get_current_event()
        window = view.get_window(Gtk.TextWindowType.TEXT)
        buffer = view.get_buffer()

        if eve and eve.window == window:
            is_known, x, y = eve.get_coords()
            _x, _y         = view.window_to_buffer_coords(Gtk.TextWindowType.TEXT, int(x), int(y))
            itr, top       = view.get_line_at_y(_y)
            if is_known: return itr.get_line()

        return buffer.get_iter_at_mark( buffer.get_insert() ).get_line()
