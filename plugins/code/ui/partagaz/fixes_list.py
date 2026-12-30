# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from .finding import Finding



REQUEST_DELAY: int  = 150
ANSWER_TIMEOUT: int = 5000



class FixesList(Gtk.ScrolledWindow):
    """ Lists fixes for a finding. Enter or double click applies one. """

    def __init__(self):
        super(FixesList, self).__init__()

        self._on_request: callable = None
        self._on_apply: callable   = None

        self._finding: Finding     = None
        self._timeout_id: int      = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_vexpand(True)
        self.set_hexpand(True)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.list_box = Gtk.ListBox()
        self.list_box.set_activate_on_single_click(False)
        # Note: Lets it hold focus while its rows are being replaced.
        self.list_box.set_can_focus(True)

        self.add(self.list_box)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.list_box.connect("row-activated", self._on_row_activated)

    def _on_row_activated(self, list_box, row: Gtk.ListBoxRow):
        finding = self._finding
        fix     = row.fix

        # Note: What's listed was made for the text as it is before the fix, so
        #       it must be gone before anyone can apply it again.
        self.show_for(finding)
        self._on_apply(finding, fix)

    def _on_delay_over(self) -> bool:
        self._timeout_id = GLib.timeout_add(ANSWER_TIMEOUT, self._on_answer_timeout)
        self._on_request(self._finding)

        return False

    def _on_answer_timeout(self) -> bool:
        self._timeout_id = None
        self._show_text("No answer from the server...")

        return False

    def set_callbacks(self, on_request: callable, on_apply: callable):
        self._on_request = on_request
        self._on_apply   = on_apply

    def show_for(self, finding: Finding):
        """ Asks for the finding's fixes, unless another is picked right after. """
        self._clear_timeout()
        self._finding = finding

        if not finding:
            self._clear()
            return

        self._show_text("Looking for fixes...")
        self._timeout_id = GLib.timeout_add(REQUEST_DELAY, self._on_delay_over)

    def show_fixes(self, finding: Finding, fixes: list[dict], message: str = ""):
        if not finding == self._finding: return

        self._clear_timeout()
        if not fixes:
            self._show_text(message or "No fixes available...")
            return

        self._clear()
        for fix in sorted(fixes, key = lambda fix: not fix.get("isPreferred")):
            self.list_box.add( self._to_row(fix) )

        self._restore_focus()

    def focus(self):
        """ Goes to the first fix, or to where they'll be if there are none yet. """
        self.list_box.grab_focus()
        self._restore_focus()

    def tear_down(self):
        self._clear_timeout()
        self.destroy()

    def _to_row(self, fix: dict) -> Gtk.ListBoxRow:
        title    = fix.get("title", "")
        disabled = fix.get("disabled")
        if not disabled: return self._create_row(title, fix)

        return self._create_row( f"{title}  ({disabled.get('reason', '')})" )

    def _create_row(self, text: str, fix: dict = None) -> Gtk.ListBoxRow:
        """ Without a fix it's only there to be read. """
        row   = Gtk.ListBoxRow()
        label = Gtk.Label(label = text)

        label.set_xalign(0.0)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_margin_start(5)
        label.set_margin_end(5)

        row.fix = fix
        row.set_tooltip_text(text)
        row.set_sensitive( not fix is None )
        row.add(label)
        row.show_all()

        return row

    def _show_text(self, text: str):
        self._clear()
        self.list_box.add( self._create_row(text) )

    def _clear(self):
        # Note: Focus would be lost with the row that has it.
        if self.list_box.get_focus_child(): self.list_box.grab_focus()

        for child in self.list_box.get_children():
            child.destroy()

    def _restore_focus(self):
        if not self.list_box.is_focus(): return

        for row in self.list_box.get_children():
            if not row.fix: continue

            self.list_box.select_row(row)
            row.grab_focus()
            return

    def _clear_timeout(self):
        if self._timeout_id is None: return

        GLib.source_remove(self._timeout_id)
        self._timeout_id = None
