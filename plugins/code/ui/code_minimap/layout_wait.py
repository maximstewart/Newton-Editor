# Python imports

# Lib imports
import gi
gi.require_version('Gdk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib

# Application imports



# Note: Changes of the height, in pixels. Smaller ones or fewer are from edits.
MIN_CHANGE: int = 100
MIN_STEPS: int  = 5
SETTLE_MS: int  = 200
LARGE_FILE: int = 5000 # Lines
# Note: Right after what Gtk uses for working out heights, so it waits for all of that.
SETTLE_PRIORITY: int = Gdk.PRIORITY_REDRAW + 10



class LayoutWait:
    """
        Hides the map while Gtk works out the heights of a large file's lines. Until
        that's done, the view can't be scrolled to the right place, and it takes
        several times longer if the map is shown.
    """

    def __init__(self, code_map):
        super(LayoutWait, self).__init__()

        self._map                  = code_map
        self._vadjustment          = None
        self._view                 = None
        self._handler_id: int      = 0
        self._buffer_id: int       = 0
        self._settle_id: int       = 0
        self._steps: int           = 0
        self._height: float        = 0.0
        self._on_settled: callable = None


    def set_callback(self, on_settled: callable):
        self._on_settled = on_settled

    def set_view(self, view, is_new_buffer: bool):
        self.clear()

        self._view        = view
        self._buffer_id   = view.connect("notify::buffer", self._on_buffer_set)
        self._vadjustment = view.get_vadjustment()
        self._height      = self._vadjustment.get_upper()
        self._handler_id  = self._vadjustment.connect("changed", self._on_changed)

        if is_new_buffer: self._on_buffer_set(view)

    def clear(self):
        if self._handler_id: self._vadjustment.disconnect(self._handler_id)
        if self._buffer_id:  self._view.disconnect(self._buffer_id)
        if self._settle_id:  GLib.source_remove(self._settle_id)

        self._vadjustment = None
        self._view        = None
        self._handler_id  = 0
        self._buffer_id   = 0
        self._settle_id   = 0
        self._steps       = 0
        self._map.set_child_visible(True)

    def _on_buffer_set(self, view, param = None):
        # Note: Drawing it once before the heights are known goes through every line.
        if view.get_buffer().get_line_count() >= LARGE_FILE: self._wait()

    def _on_changed(self, vadjustment):
        change       = abs( vadjustment.get_upper() - self._height )
        self._height = vadjustment.get_upper()
        if change < MIN_CHANGE: return

        self._steps += 1
        if self._steps >= MIN_STEPS:
            self._wait()
            return

        self._start_timer()

    def _wait(self):
        # Note: It keeps the map's space, so nothing moves.
        self._map.set_child_visible(False)
        self._start_timer()

    def _start_timer(self):
        if self._settle_id: GLib.source_remove(self._settle_id)
        # Note: Heights can take a while to start changing, but then do so all the time.
        #       It'd wait for the highlighting too with the low priority.
        priority        = SETTLE_PRIORITY if self._steps < MIN_STEPS else GLib.PRIORITY_DEFAULT
        self._settle_id = GLib.timeout_add(SETTLE_MS, self._settle, priority = priority)

    def _settle(self) -> bool:
        self._settle_id = 0
        self._steps     = 0

        self._map.set_child_visible(True)
        self._on_settled()

        return False
