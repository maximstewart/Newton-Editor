# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk

# Application imports



# Note: After Gtk has worked out heights of lines, but before it draws.
SYNC_PRIORITY: int = Gdk.PRIORITY_REDRAW - 5



class Scrubber:
    """
        Keeps the map at the code that the view shows, and lets the part that marks it
        be dragged. The map does this by itself, but only when the view scrolls, and
        by a share of its height that's off for large files.
    """

    def __init__(self, code_map):
        super(Scrubber, self).__init__()

        self._map                   = code_map
        self._view                  = None
        self._handlers: list[tuple] = []
        self._changed_id: int       = 0
        self._sync_id: int          = 0
        # Note: Where a drag started, as y in the map and how far the view was scrolled.
        self._press_y: float        = None
        self._press_value: float    = None


    def set_view(self, view):
        self.clear()
        self._view = view

        vadjustment      = view.get_vadjustment()
        self._changed_id = vadjustment.connect("changed", self.queue_sync)
        self._handlers   = [
            (vadjustment, self._changed_id),
            ( vadjustment, vadjustment.connect("value-changed", self._on_scrolled) ),
            ( view, view.connect("destroy", lambda widget: self.clear()) )
        ]

        self.queue_sync()

    def clear(self):
        for widget, handler_id in self._handlers: widget.disconnect(handler_id)
        if self._sync_id: GLib.source_remove(self._sync_id)

        self._handlers = []
        self._sync_id  = 0
        self._view     = None
        self._press_y  = None

    def queue_sync(self, *args):
        """ Waits for Gtk to be done, as heights of lines change in between. """
        if self._sync_id or not self._view: return
        self._sync_id = GLib.idle_add(self._on_idle, priority = SYNC_PRIORITY)

    def press(self, eve) -> bool:
        """ Returns True if it's on the marked part, as the map would jump then. """
        if not self._view: return False

        top, height       = self._get_place()
        self._press_y     = eve.y
        self._press_value = None

        return top <= eve.y < top + height

    def drag(self, eve) -> bool:
        if not self._view or self._press_y is None: return False

        vadjustment = self._view.get_vadjustment()
        # Note: Only now, as a press next to it has scrolled the view since.
        if self._press_value is None: self._press_value = vadjustment.get_value()

        _, height = self._get_place()
        track     = min( self._map.get_allocated_height(), self._get_height(self._map) ) - height
        if track > 0:
            share = (eve.y - self._press_y) / track
            vadjustment.set_value( self._press_value + share * self._get_range(vadjustment) )

        return True

    def release(self):
        self._press_y = None

    def _on_scrolled(self, vadjustment):
        # Note: Not queued, as it'd be drawn at the wrong place first.
        self._sync()

    def _on_idle(self) -> bool:
        self._sync_id = 0
        self._sync()

        return False

    def _sync(self):
        # Note: It's hidden while there's more to work out, and gets synced after.
        if not self._view.get_realized() or not self._map.get_mapped(): return

        self._sync_margin()

        vadjustment     = self._view.get_vadjustment()
        map_vadjustment = self._map.get_vadjustment()
        scroll_range    = self._get_range(vadjustment)
        share           = vadjustment.get_value() / scroll_range if scroll_range else 0.0
        track           = map_vadjustment.get_page_size() - self._get_scrubber_height()

        # Note: The marked part goes from the top to the bottom, just like a scrollbar.
        map_vadjustment.set_value( self._get_map_line_y() - share * max(track, 0) )
        self._update_place(vadjustment)

    def _update_place(self, vadjustment):
        # Note: Has the map work out again where the marked part is. That also
        #       tells us of a change, which would never end.
        with vadjustment.handler_block(self._changed_id): vadjustment.notify("upper")

    def _sync_margin(self):
        """ The view can scroll past the end, so the map needs as much space there. """
        share  = self._get_font_height(self._map) / self._get_font_height(self._view)
        margin = round( self._view.get_bottom_margin() * share )

        # Note: Gtk works out the height of every line again if it's set.
        if not margin == self._map.get_bottom_margin(): self._map.set_bottom_margin(margin)

    def _get_font_height(self, view) -> int:
        _, height = view.create_pango_layout("X").get_pixel_size()
        return max(height, 1)

    def _get_place(self) -> tuple[int, int]:
        """ Where the marked part is in the map, and how high it is. """
        _, top = self._map.buffer_to_window_coords(
            Gtk.TextWindowType.WIDGET, 0, self._get_map_line_y()
        )

        return top, self._get_scrubber_height()

    def _get_map_line_y(self) -> int:
        """ Of the first line that the view shows. """
        itr, _ = self._view.get_line_at_y( self._view.get_visible_rect().y )
        return self._map.get_line_yrange(itr).y

    def _get_scrubber_height(self) -> float:
        return self._view.get_allocated_height() \
            * self._get_height(self._map) / max( self._get_height(self._view), 1 )

    def _get_height(self, view) -> int:
        """ Of all its text and margins. """
        return view.get_preferred_height().natural_height

    def _get_range(self, vadjustment) -> float:
        return max( vadjustment.get_upper() - vadjustment.get_page_size(), 0.0 )
