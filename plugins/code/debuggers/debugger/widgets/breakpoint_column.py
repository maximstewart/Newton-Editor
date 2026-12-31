# Python imports
import math

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import Gdk
from gi.repository import Gtk
from gi.repository import GtkSource

# Application imports



WIDTH: int    = 16
RADIUS: float = 5.0
RED: tuple    = (0.86, 0.27, 0.27)
GREY: tuple   = (0.55, 0.55, 0.55)
YELLOW: tuple = (0.95, 0.77, 0.06)



class BreakpointColumn(GtkSource.GutterRenderer):
    """ Right of the line numbers: Breakpoints, and where the program stopped. """

    def __init__(self):
        super(BreakpointColumn, self).__init__()

        self._get_breakpoint: callable = None
        self._is_current: callable     = None
        self._on_click: callable       = None
        self._on_edit: callable        = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_size(WIDTH)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        ...

    def set_callbacks(
        self, get_breakpoint: callable, is_current: callable, on_click: callable
    ):
        """ All get the buffer and line. """
        self._get_breakpoint = get_breakpoint
        self._is_current     = is_current
        self._on_click       = on_click

    def set_edit_callback(self, on_edit: callable):
        """ Gets the view, where in it the breakpoint is, and the breakpoint. """
        self._on_edit = on_edit

    def do_query_activatable(self, itr: Gtk.TextIter, area, eve) -> bool:
        return eve.type == Gdk.EventType.BUTTON_PRESS and eve.button.button in [1, 3]

    def do_activate(self, itr: Gtk.TextIter, area, eve):
        if eve.button.button == 1:
            self._on_click( itr.get_buffer(), itr.get_line() )
            return

        breakpoint = self._get_breakpoint( itr.get_buffer(), itr.get_line() )
        if not breakpoint: return

        # Note: Copied as it's only valid during this call.
        place        = Gdk.Rectangle()
        place.x      = area.x
        place.y      = area.y
        place.width  = area.width
        place.height = area.height

        self._on_edit( self.get_view(), place, breakpoint )

    def do_query_tooltip(self, itr: Gtk.TextIter, area, x: int, y: int, tooltip) -> bool:
        breakpoint = self._get_breakpoint( itr.get_buffer(), itr.get_line() )
        if not breakpoint: return False

        text = "\n".join( filter( None, [breakpoint.get_details(), breakpoint.message] ) )
        tooltip.set_text(text)

        return bool(text)

    def do_draw(self, cr, background_area, cell_area, start, end, state):
        buffer     = start.get_buffer()
        line       = start.get_line()
        breakpoint = self._get_breakpoint(buffer, line)
        # Note: Wrapped lines are taller, but have their number in the first row.
        height     = min( cell_area.height, self._get_row_height(start) )

        cr.save()
        cr.translate( cell_area.x + cell_area.width / 2, cell_area.y + height / 2 )

        if breakpoint: self._draw_breakpoint(cr, breakpoint)
        if self._is_current(buffer, line): self._draw_arrow(cr)

        cr.restore()

    def _get_row_height(self, itr: Gtk.TextIter) -> int:
        return self.get_view().get_iter_location(itr).height or RADIUS * 2

    def _draw_breakpoint(self, cr, breakpoint):
        cr.set_source_rgb( *(RED if breakpoint.is_enabled else GREY) )

        if breakpoint.log_message:
            self._trace_diamond(cr)
        else:
            cr.arc(0, 0, RADIUS, 0, 2 * math.pi)

        if not breakpoint.is_verified or not breakpoint.is_enabled:
            cr.set_line_width(1.5)
            cr.stroke()
            return

        cr.fill()

        if breakpoint.condition or breakpoint.hit_condition: self._draw_condition(cr)

    def _trace_diamond(self, cr):
        cr.move_to(0, -RADIUS)
        cr.line_to(RADIUS, 0)
        cr.line_to(0, RADIUS)
        cr.line_to(-RADIUS, 0)
        cr.close_path()

    def _draw_condition(self, cr):
        cr.set_source_rgb(1, 1, 1)
        for y in [-1.5, 1.5]:
            cr.rectangle(-2.5, y - 0.5, 5, 1)

        cr.fill()

    def _draw_arrow(self, cr):
        cr.move_to(-RADIUS, -4)
        cr.line_to(RADIUS, 0)
        cr.line_to(-RADIUS, 4)
        cr.close_path()

        cr.set_source_rgb(*YELLOW)
        cr.fill_preserve()
        cr.set_source_rgb(0, 0, 0)
        cr.set_line_width(0.5)
        cr.stroke()
