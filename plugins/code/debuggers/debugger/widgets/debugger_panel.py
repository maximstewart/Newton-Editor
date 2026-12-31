# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from .breakpoints_tab import BreakpointsTab
from .console import Console
from .evaluate_bar import EvaluateBar
from .frames_list import FramesList
from .toolbar import Toolbar
from .variables_tree import VariablesTree



BINDING: str        = "<Shift><Control>d"
PANEL_HEIGHT: int   = 240
FRAMES_SHARE: float = 0.33



class DebuggerPanel(Gtk.Box):
    """
        Debugger tab:    The call stack, and the variables of the picked call.
        Console tab:     The program's terminal.
        Breakpoints tab: All of them, and which exceptions to stop at.

        Escape closes, unless the console has the focus.
    """

    def __init__(self):
        super(DebuggerPanel, self).__init__()

        self._on_close: callable = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.ctx = self.get_style_context()
        self.ctx.add_class("debugger-panel")

        self.set_orientation(Gtk.Orientation.VERTICAL)
        self.set_hexpand(True)

    def _setup_signals(self):
        self.connect("key-press-event", self._on_key_press)
        self.connect("key-release-event", self._on_key_release)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.toolbar         = Toolbar()
        self.stack           = Gtk.Stack()
        switcher             = Gtk.StackSwitcher()

        self.paned           = Gtk.Paned()
        variables_box        = Gtk.Box(orientation = Gtk.Orientation.VERTICAL)
        self.frames_list     = FramesList()
        self.variables_tree  = VariablesTree()
        self.evaluate_bar    = EvaluateBar()
        self.console         = Console()
        self.breakpoints_tab = BreakpointsTab()

        variables_box.add(self.variables_tree)
        variables_box.add(self.evaluate_bar)
        self.paned.pack1(self.frames_list, True, False)
        self.paned.pack2(variables_box, True, False)

        self.stack.add_titled(self.paned, "debugger", "Debugger")
        self.stack.add_titled(self.console, "console", "Console")
        self.stack.add_titled(self.breakpoints_tab, "breakpoints", "Breakpoints")
        # Note: Set as it would otherwise expand since the lists do.
        self.stack.set_vexpand(False)
        self.stack.set_size_request(-1, PANEL_HEIGHT)
        switcher.set_stack(self.stack)

        self.toolbar.add_switcher(switcher)

        self.add(self.toolbar)
        self.add(self.stack)

        self._setup_widget_signals()

        self.toolbar.show_all()
        self.stack.show_all()

    def _setup_widget_signals(self):
        # Note: The terminal would send it to the program, which 'Control + d'
        #       tells that there is no more input.
        self.console.terminal.connect("key-press-event", self._on_terminal_key_press)
        self.paned.connect("size-allocate", self._on_paned_allocate)

    def set_callback(self, on_close: callable):
        self._on_close = on_close

    def toggle(self):
        self.close() if self.is_visible() else self.open()

    def open(self):
        self.show()
        self._focus_tab()

    def close(self):
        self.hide()
        self._on_close()

    def show_debugger(self):
        self.show()
        self.stack.set_visible_child(self.paned)

    def show_console(self):
        self.show()
        self.stack.set_visible_child(self.console)

    def _focus_tab(self):
        if self.stack.get_visible_child() is self.console:
            self.console.focus()
            return

        if self.stack.get_visible_child() is self.breakpoints_tab:
            self.breakpoints_tab.tree_view.grab_focus()
            return

        self.frames_list.tree_view.grab_focus()

    def _on_paned_allocate(self, paned, allocation):
        paned.disconnect_by_func(self._on_paned_allocate)
        GLib.idle_add( paned.set_position, int(allocation.width * FRAMES_SHARE) )

    def _on_terminal_key_press(self, widget, eve) -> bool:
        return self._is_binding(eve)

    def _on_key_press(self, widget, eve) -> bool:
        if not eve.keyval == Gdk.KEY_Escape: return False
        if self.console.terminal.is_focus():  return False

        self.close()
        return True

    def _on_key_release(self, widget, eve) -> bool:
        # Note: The editor toggles us on release too, so closing on press would
        #       have it get the release and open us again.
        if not self._is_binding(eve): return False

        self.close()
        return True

    def _is_binding(self, eve) -> bool:
        keyval, modifiers = Gtk.accelerator_parse(BINDING)
        pressed           = eve.state & Gtk.accelerator_get_default_mod_mask()

        return Gdk.keyval_to_lower(eve.keyval) == keyval and pressed == modifiers
