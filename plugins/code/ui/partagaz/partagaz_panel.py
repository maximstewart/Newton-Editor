# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from .finding import Finding, SEVERITIES
from .fixes_menu import FixesMenu



PANEL_HEIGHT: int = 220



class PartagazPanel(Gtk.Box):
    """
        Lists findings, worst on top. Enter or double click goes to one.
        Right click or the menu key lists fixes for one.
    """

    def __init__(self):
        super(PartagazPanel, self).__init__()

        self._on_select: callable     = None
        self._on_menu: callable       = None
        self._findings: list[Finding] = []

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.ctx = self.get_style_context()
        self.ctx.add_class("partagaz-panel")

        self.set_orientation(Gtk.Orientation.VERTICAL)
        self.set_hexpand(True)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        header          = Gtk.Box()
        self.title_lbl  = Gtk.Label(label = "No diagnostics found...")
        self.hide_bttn  = Gtk.Button(label = "X")

        self.scroll_win = Gtk.ScrolledWindow()
        # Severity, color, message, origin, location, tooltip, Finding
        self.store      = Gtk.ListStore(str, str, str, str, str, str, object)
        self.tree_view  = Gtk.TreeView(model = self.store)
        self.fixes_menu = FixesMenu()

        self.title_lbl.set_xalign(0.0)
        self.title_lbl.set_ellipsize(Pango.EllipsizeMode.END)

        self.tree_view.set_tooltip_column(5)
        self.tree_view.set_search_column(2)
        self.tree_view.append_column( self._create_column("Severity", 0) )
        self.tree_view.append_column( self._create_column("Message", 2, True) )
        self.tree_view.append_column( self._create_column("Found By", 3) )
        self.tree_view.append_column( self._create_column("Location", 4) )

        self.fixes_menu.attach_to_widget(self.tree_view, None)

        self.scroll_win.set_size_request(-1, PANEL_HEIGHT)
        self.scroll_win.add(self.tree_view)

        header.pack_start(self.title_lbl, True, True, 5)
        header.pack_start(self.hide_bttn, False, False, 0)

        self.add(header)
        self.add(self.scroll_win)

        self._setup_widget_signals()

        header.show_all()
        self.scroll_win.show_all()

    def _setup_widget_signals(self):
        self.hide_bttn.connect("clicked", lambda widget: self.hide())
        self.tree_view.connect("row-activated", self._on_row_activated)
        self.tree_view.connect("button-press-event", self._on_button_press)
        self.tree_view.connect("popup-menu", self._on_popup_menu)

    def _create_column(
        self, title: str, column_id: int, is_expanding: bool = False
    ) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText()
        column   = Gtk.TreeViewColumn(title, renderer, text = column_id)

        if column_id == 0:
            column.add_attribute(renderer, "foreground", 1)

        if is_expanding:
            renderer.set_property("ellipsize", Pango.EllipsizeMode.END)

        column.set_expand(is_expanding)
        column.set_resizable(True)

        return column

    def _on_row_activated(self, tree_view, path: Gtk.TreePath, column):
        self._on_select( self.store[path][6] )

    def _on_button_press(self, tree_view, eve) -> bool:
        if not eve.triggers_context_menu(): return False

        target = tree_view.get_path_at_pos( int(eve.x), int(eve.y) )
        if not target: return False

        tree_view.grab_focus()
        tree_view.set_cursor(target[0], None, False)

        x, y = tree_view.convert_bin_window_to_widget_coords( int(eve.x), int(eve.y) )
        self._request_menu( self.store[ target[0] ][6], x, y )

        return True

    def _on_popup_menu(self, tree_view) -> bool:
        finding = self._get_selected()
        if not finding: return False

        path, column = tree_view.get_cursor()
        area         = tree_view.get_cell_area(path, column)
        x, y         = tree_view.convert_bin_window_to_widget_coords(
            area.x, area.y + area.height
        )
        self._request_menu(finding, x, y)

        return True

    def _request_menu(self, finding: Finding, x: int, y: int):
        rect        = Gdk.Rectangle()
        rect.x      = x
        rect.y      = y
        rect.width  = 1
        rect.height = 1

        self.show_message("Looking for fixes...")
        self.fixes_menu.wait_for(finding, rect)
        self._on_menu(finding)

    def set_callbacks(self, on_select: callable, on_menu: callable):
        self._on_select = on_select
        self._on_menu   = on_menu

    def toggle(self):
        self.hide() if self.is_visible() else self.show()

    def show_message(self, message: str):
        self.title_lbl.set_text(message)

    def show_summary(self):
        self.show_message( self._get_summary(self._findings) )

    def show_findings(self, findings: list[Finding]):
        self.show_message( self._get_summary(findings) )
        if findings == self._findings: return

        selected       = self._get_selected()
        adjustment     = self.scroll_win.get_vadjustment()
        position       = adjustment.get_value()
        self._findings = findings

        self.store.clear()
        for finding in findings:
            self.store.append( self._to_row(finding) )

        # Note: Servers resend as one types, which must not lose the user's place.
        if selected in findings:
            self.tree_view.get_selection().select_path( findings.index(selected) )

        GLib.idle_add(adjustment.set_value, position)

    def _get_selected(self) -> Finding:
        model, itr = self.tree_view.get_selection().get_selected()
        return model[itr][6] if itr else None

    def _to_row(self, finding: Finding) -> list:
        name, color = SEVERITIES[finding.severity]
        summary     = finding.message.split("\n")[0]
        tooltip     = GLib.markup_escape_text(
            f"{finding.message}\n\n{finding.fpath}:{finding.start[0] + 1}"
        )

        return [
            name, color, summary, finding.origin, finding.location, tooltip, finding
        ]

    def _get_summary(self, findings: list[Finding]) -> str:
        if not findings: return "No diagnostics found..."

        counts = []
        for severity, (name, _) in SEVERITIES.items():
            count = len([ item for item in findings if item.severity == severity ])
            if count: counts.append(f"{name}: {count}")

        return f"Diagnostics ({len(findings)})   " + "   ".join(counts)
