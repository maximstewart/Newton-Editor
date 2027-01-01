# Python imports

# Lib imports
import gi
gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import Gdk
from gi.repository import Gtk
from gi.repository import GtkSource

# Application imports
from ..dto import DiffLine, LineKind
from .line_numbers import LineNumbers



# Note: See-through, so that they fit to light and dark styles.
LINE_ALPHA: float   = 0.2
SPAN_ALPHA: float   = 0.35
FILLER_COLOR: tuple = (0.5, 0.5, 0.5, 0.12)



class DiffSide(GtkSource.View):
    """ One version of the file, which can only be read. """

    def __init__(self, sign: str, color: tuple[float, float, float]):
        super(DiffSide, self).__init__()

        self._sign: str    = sign
        self._color: tuple = color

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.get_style_context().add_class("source-view")
        self.set_editable(False)
        # Note: Without it, Gtk has no keys for selecting text.
        self.set_cursor_visible(True)
        self.set_monospace(True)
        self.set_tab_width(4)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.buffer  = GtkSource.Buffer()
        self.numbers = LineNumbers(self._sign)

        self.buffer.create_tag(
            "changed", paragraph_background_rgba = Gdk.RGBA(*self._color, LINE_ALPHA)
        )
        self.buffer.create_tag("filler", paragraph_background_rgba = Gdk.RGBA(*FILLER_COLOR))
        self.buffer.create_tag("span", background_rgba = Gdk.RGBA(*self._color, SPAN_ALPHA))

        self.set_buffer(self.buffer)
        self.get_gutter(Gtk.TextWindowType.LEFT).insert(self.numbers, 0)

    def set_look(self, scheme: GtkSource.StyleScheme, language: GtkSource.Language):
        self.buffer.set_style_scheme(scheme)
        self.buffer.set_language(language)

    def show_lines(self, lines: list[DiffLine], changes: list[tuple[int, int]]):
        # Note: Only lines with an end can have a color if they are empty.
        self.buffer.begin_not_undoable_action()
        self.buffer.set_text( "".join(f"{line.text}\n" for line in lines) )
        self.buffer.end_not_undoable_action()

        self.numbers.show_lines(lines)

        for start, end in changes:
            # Note: Fillers are always at the end of a change.
            filler = next(
                (i for i in range(start, end) if lines[i].kind == LineKind.FILLER), end
            )
            self._tag("changed", start, filler)
            self._tag("filler", filler, end)

            for i in range(start, filler):
                if lines[i].span: self._tag_span(i, lines[i].span)

    def scroll_to_line(self, line: int):
        self.buffer.place_cursor( self.buffer.get_iter_at_line(line) )
        # Note: By a mark, as positions are only known once the text is laid out.
        self.scroll_to_mark(self.buffer.get_insert(), 0.0, True, 0.0, 0.3)

    def _tag(self, name: str, start: int, end: int):
        if start == end: return

        self.buffer.apply_tag_by_name(
            name, self.buffer.get_iter_at_line(start), self.buffer.get_iter_at_line(end)
        )

    def _tag_span(self, line: int, span: tuple[int, int]):
        self.buffer.apply_tag_by_name(
            "span", *[ self.buffer.get_iter_at_line_offset(line, column) for column in span ]
        )
