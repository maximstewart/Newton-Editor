# Python imports
import re

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')

from gi.repository import Gtk
from gi.repository import PangoCairo

# Application imports
from ..dto import Frame, Variable



GAP: int               = 24
MAX_VALUE: int         = 60
ALPHA: float           = 0.55
# Note: Attributes of other things can have the same name.
NAME: re.Pattern       = re.compile(r"(?<![\w.])[^\W\d]\w*")
DEFINITION: re.Pattern = re.compile(r"\s*(async\s+)?(def|class|func)\b")
# Note: Those that aren't worth the space.
HIDDEN_TYPES: set[str] = {"module", "type"}



class InlineValues:
    """
        Shows the values of variables after the lines of the function that use
        them, up to where it stopped. It's only drawn, so the text stays as is.
    """

    def __init__(self):
        super(InlineValues, self).__init__()

        self._buffer                = None
        self._texts: dict[int, str] = {}
        self._changed_id: int       = None
        self._views: dict           = {}


    def add_view(self, view):
        self._views[view] = view.connect_after("draw", self._on_draw)

    def remove_view(self, view):
        handler_id = self._views.pop(view, None)
        if handler_id: view.disconnect(handler_id)

    def show(self, buffer, frame: Frame, variables: list[Variable]):
        self.clear()

        values = {
            item.name: self._shorten(item.value)
            for item in variables if item.value and not item.type in HIDDEN_TYPES
        }

        self._buffer     = buffer
        self._changed_id = buffer.connect("changed", self._on_buffer_changed)

        for line in self._get_lines(frame):
            names = [ name for name in self._get_names(line) if name in values ]
            if names:
                self._texts[line] = "   ".join( f"{name} = {values[name]}" for name in names )

        self._redraw()

    def clear(self):
        if not self._buffer: return

        self._buffer.disconnect(self._changed_id)

        self._buffer     = None
        self._changed_id = None
        self._texts      = {}
        self._redraw()

    def _redraw(self):
        for view in self._views:
            view.queue_draw()

    def _shorten(self, value: str) -> str:
        value = " ".join( value.split() )
        return value if len(value) <= MAX_VALUE else f"{value[:MAX_VALUE]}..."

    def _get_lines(self, frame: Frame) -> list[int]:
        """ Those of the function, but not of other ones that are inside of it. """
        last  = min( frame.line, self._buffer.get_line_count() - 1 )
        first = self._get_first_line(frame, last)
        lines = []
        inner = None

        for line in range(first, last + 1):
            text = self._get_text(line)
            if not text.strip(): continue

            indent = self._get_indent(text)
            if not inner is None and indent > inner: continue

            inner = indent if DEFINITION.match(text) and not line == first else None
            lines.append(line)

        return lines

    def _get_first_line(self, frame: Frame, last: int) -> int:
        # Note: Such as '<module>', which is the whole file.
        if frame.name.strip("<>") == "module": return 0

        # Note: Can be like 'Class::name(int)', depending on the language.
        name = re.search( r"([^\W\d]\w*)\W*$", frame.name.split("(")[0] )
        if not name: return last

        text       = self._get_text(last)
        # Note: The end of a function is as far to the left as its start.
        max_indent = self._get_indent(text) + text.strip().startswith("}")
        pattern    = re.compile( rf"(?<![\w.]){re.escape( name.group(1) )}\s*\(" )

        for line in range(last, -1, -1):
            text = self._get_text(line)
            if not pattern.search(text): continue
            if self._get_indent(text) < max_indent or DEFINITION.match(text): return line

        return last

    def _get_names(self, line: int) -> list[str]:
        names = []
        start = self._buffer.get_iter_at_line(line)

        for match in NAME.finditer( self._get_text(line) ):
            itr = start.copy()
            itr.forward_chars( match.start() )

            if match.group() in names: continue
            if any(
                self._buffer.iter_has_context_class(itr, name) for name in ["string", "comment"]
            ): continue

            names.append( match.group() )

        return names

    def _get_text(self, line: int) -> str:
        start = self._buffer.get_iter_at_line(line)
        end   = start.copy()
        if not end.ends_line(): end.forward_to_line_end()

        return self._buffer.get_text(start, end, True)

    def _get_indent(self, text: str) -> int:
        text = text.expandtabs(4)
        return len(text) - len( text.lstrip() )

    def _on_buffer_changed(self, buffer):
        # Note: The lines aren't what's running anymore.
        self.clear()

    def _on_draw(self, view, cr) -> bool:
        if not self._texts or not view.get_buffer() is self._buffer: return False

        area       = view.get_visible_rect()
        x, y       = view.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, area.x, area.y)
        first, top = view.get_line_at_y(area.y)
        last, top  = view.get_line_at_y(area.y + area.height)
        color      = view.get_style_context().get_color( view.get_state_flags() )

        cr.save()
        # Note: Else it would be over the line numbers if scrolled sideways.
        cr.rectangle(x, y, area.width, area.height)
        cr.clip()
        cr.set_source_rgba(color.red, color.green, color.blue, ALPHA)

        for line in range( first.get_line(), last.get_line() + 1 ):
            if line in self._texts: self._draw_text(view, cr, line)

        cr.restore()

        return False

    def _draw_text(self, view, cr, line: int):
        itr = self._buffer.get_iter_at_line(line)
        if not itr.ends_line(): itr.forward_to_line_end()

        # Note: Folded lines don't have a height.
        if not view.get_line_yrange(itr).height: return

        place  = view.get_iter_location(itr)
        x, y   = view.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, place.x, place.y)
        layout = view.create_pango_layout( self._texts[line] )

        layout.set_single_paragraph_mode(True)
        cr.move_to(x + GAP, y)
        PangoCairo.show_layout(cr, layout)
