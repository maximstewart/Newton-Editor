# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import Gtk
from gi.repository import GtkSource

# Application imports
from ..dto import DiffLine, LineKind



PADDING: int = 6



class LineNumbers(GtkSource.GutterRendererText):
    """ Those of the file, with a sign for changed lines. Fillers have none. """

    def __init__(self, sign: str):
        super(LineNumbers, self).__init__()

        self._sign: str             = sign
        self._lines: list[DiffLine] = []
        self._digits: int           = 1

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_padding(PADDING, -1)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        ...

    def show_lines(self, lines: list[DiffLine]):
        self._lines  = lines
        self._digits = len( str( max( (line.number for line in lines), default = 0 ) ) )

        self.set_size( self.measure( "0" * (self._digits + 2) )[0] )
        self.queue_draw()

    def get_line_text(self, index: int) -> str:
        line = self._lines[index] if index < len(self._lines) else None
        if not line or not line.number: return ""

        sign = self._sign if line.kind == LineKind.CHANGED else " "
        return f"{line.number:>{self._digits}} {sign}"

    def do_query_data(self, start: Gtk.TextIter, end: Gtk.TextIter, state):
        self.set_text( self.get_line_text( start.get_line() ), -1 )
