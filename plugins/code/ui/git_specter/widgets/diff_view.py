# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import GtkSource

# Application imports
from ..dto import Diff
from .diff_side import DiffSide



RED: tuple   = (0.9, 0.25, 0.25)
GREEN: tuple = (0.2, 0.75, 0.3)



class DiffView(Gtk.Paned):
    """ Two versions of a file next to each other, which scroll together. """

    def __init__(self):
        super(DiffView, self).__init__()

        self._changes: list[tuple[int, int]] = []
        self._change: int                    = 0
        # Note: Where it's scrolled to.
        self._line: int                      = 0
        self._is_scrolling: bool             = False
        self._scroll_id: int                 = None
        self._is_halved: bool                = False

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_hexpand(True)
        self.set_vexpand(True)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.left       = DiffSide("-", RED)
        self.right      = DiffSide("+", GREEN)
        self.left_lbl   = Gtk.Label()
        self.right_lbl  = Gtk.Label()
        # Note: One for both, which works as they have the same number of lines.
        self.adjustment = Gtk.Adjustment()
        left_win        = Gtk.ScrolledWindow(vadjustment = self.adjustment)
        right_win       = Gtk.ScrolledWindow(vadjustment = self.adjustment)

        # Note: Both need the same height, so neither can have a bar that the other hasn't.
        left_win.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.EXTERNAL)
        right_win.set_policy(Gtk.PolicyType.ALWAYS, Gtk.PolicyType.ALWAYS)

        # Note: Both can change their size, so that Gtk keeps their shares.
        self.pack1( self._create_side(self.left_lbl, left_win, self.left), True, True )
        self.pack2( self._create_side(self.right_lbl, right_win, self.right), True, True )

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        left, right = self.left.get_hadjustment(), self.right.get_hadjustment()
        left.connect("value-changed", self._on_scroll_sideways, right)
        right.connect("value-changed", self._on_scroll_sideways, left)
        self.connect("destroy", lambda widget: self._clear_scroll())

    def _create_side(
        self, label: Gtk.Label, scroll_win: Gtk.ScrolledWindow, side: DiffSide
    ) -> Gtk.Box:
        box = Gtk.Box(orientation = Gtk.Orientation.VERTICAL)

        scroll_win.set_vexpand(True)
        scroll_win.add(side)
        box.add(label)
        box.add(scroll_win)

        return box

    def do_size_allocate(self, allocation):
        # Note: Only the first time, as the user can drag the handle.
        if not self._is_halved and allocation.width > 1:
            self._is_halved = True
            self.set_position( (allocation.width - self.style_get_property("handle-size")) // 2 )

        Gtk.Paned.do_size_allocate(self, allocation)

    def _on_scroll_sideways(self, adjustment, other):
        # Note: The other one may have shorter lines, and would take us back with it.
        if self._is_scrolling: return

        self._is_scrolling = True
        other.set_value( adjustment.get_value() )
        self._is_scrolling = False

    def set_look(self, scheme: GtkSource.StyleScheme, language: GtkSource.Language):
        for side in (self.left, self.right): side.set_look(scheme, language)

    def set_titles(self, left: str, right: str):
        self.left_lbl.set_text(left)
        self.right_lbl.set_text(right)

    def show_diff(self, diff: Diff, number: int = 0):
        """ Starts at the line with that number on the right, or else at the first change. """
        self._changes = diff.changes
        self._change  = 0
        self._line    = self._changes[0][0] if self._changes else 0

        if number: self._find_line(diff, number)

        self._clear_scroll()
        self.left.show_lines(diff.left, diff.changes)
        self.right.show_lines(diff.right, diff.changes)
        self._scroll()

    def move_change(self, step: int):
        """ Stays at the first and last one. """
        self._change = max( 0, min(self._change + step, len(self._changes) - 1) )
        self._line   = self._changes[self._change][0] if self._changes else 0
        self._scroll()

    def _find_line(self, diff: Diff, number: int):
        line = next( (i for i, item in enumerate(diff.right) if item.number == number), None )
        if line is None: return

        self._line = line
        # Note: So that the keys go on from there.
        for i, (start, end) in enumerate(diff.changes):
            if start <= line < end: self._change = i

    def _clear_scroll(self):
        if self._scroll_id: GLib.source_remove(self._scroll_id)
        self._scroll_id = None

    def _on_laid_out(self) -> bool:
        self._scroll_id = None
        self._scroll_to_line()

        return False

    def _scroll(self):
        self._scroll_to_line()
        # Note: Gtk works out the heights of new lines bit by bit, and one side stops the
        #       other from getting past its own. This is run once it's done with that.
        self._clear_scroll()
        self._scroll_id = GLib.idle_add(self._on_laid_out)

    def _scroll_to_line(self):
        for side in (self.left, self.right): side.scroll_to_line(self._line)
