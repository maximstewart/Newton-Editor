# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import Gdk
from gi.repository import Gtk
from gi.repository import GtkSource

# Application imports
from ..dto import BlameLine, BlameResult, Commit
from ..utils import to_date, to_date_time



PADDING: int     = 6
MAX_AUTHOR: int  = 20
# Note: As long as 'Yesterday', so that the names line up, whatever the day is.
DATE_LENGTH: int = 9



class BlameColumn(GtkSource.GutterRendererText):
    """ Left of the line numbers: When a line was written, and by whom. """

    def __init__(self):
        super(BlameColumn, self).__init__()

        self._result: BlameResult = BlameResult()
        self._on_click: callable  = None
        self._on_open: callable   = None
        # Note: Its line, and when it was.
        self._last_press: tuple   = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_padding(PADDING, -1)
        # Note: Wrapped lines have it in their first row, as their number.
        self.set_alignment_mode(GtkSource.GutterRendererAlignmentMode.FIRST)
        self.set_visible(False)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        ...

    def set_callbacks(self, on_click: callable, on_open: callable):
        """ 'on_click' gets the line's commit. 'on_open' gets the view and the 'BlameLine'. """
        self._on_click = on_click
        self._on_open  = on_open

    def show_result(self, result: BlameResult):
        """ Nothing is shown for None. """
        self._result = result or BlameResult()

        self.fit_to_text()
        self.queue_draw()

    def fit_to_text(self):
        authors = { line.commit.author for line in self._result.lines if line }
        texts   = [ self._to_text("", author) for author in authors ]
        if self._result.status: texts.append(self._result.status)

        self.set_visible( bool(texts) )
        if texts: self.set_size( max( self.measure(text)[0] for text in texts ) )

    def get_line_text(self, line: int) -> str:
        if self._result.status: return self._result.status if line == 0 else ""

        commit = self._get_commit(line)
        return self._to_text( to_date(commit.time), commit.author ) if commit else ""

    def do_query_data(self, start: Gtk.TextIter, end: Gtk.TextIter, state):
        self.set_text( self.get_line_text( start.get_line() ), -1 )

    def do_query_activatable(self, itr: Gtk.TextIter, area, eve) -> bool:
        if not eve.type == Gdk.EventType.BUTTON_PRESS or not eve.button.button == 1: return False
        return bool( self._get_line( itr.get_line() ) )

    def do_activate(self, itr: Gtk.TextIter, area, eve):
        line = self._get_line( itr.get_line() )

        if self._is_double_click( itr.get_line(), eve.get_time() ):
            self._on_open(self.get_view(), line)
        else:
            self._on_click(line.commit)

    def _is_double_click(self, line: int, time: int) -> bool:
        """ Gutters only get told about single presses. """
        last             = self._last_press
        self._last_press = (line, time)
        if not last or not last[0] == line: return False

        limit = self.get_view().get_settings().get_property("gtk-double-click-time")
        if time - last[1] > limit: return False

        # Note: A third press starts over.
        self._last_press = None
        return True

    def do_query_tooltip(self, itr: Gtk.TextIter, area, x: int, y: int, tooltip) -> bool:
        commit = self._get_commit( itr.get_line() )
        if not commit: return False

        tooltip.set_text(
            f"Commit: {commit.id}\nAuthor: {commit.author}\n"
            f"Date: {to_date_time(commit.time)}\n\n{commit.message}"
        )
        return True

    def _get_line(self, index: int) -> BlameLine:
        lines = self._result.lines
        return lines[index] if index < len(lines) else None

    def _get_commit(self, index: int) -> Commit:
        line = self._get_line(index)
        return line.commit if line else None

    def _to_text(self, date: str, author: str) -> str:
        if len(author) > MAX_AUTHOR: author = f"{author[:MAX_AUTHOR - 1]}…"
        return f"{date:<{DATE_LENGTH}} {author}"
