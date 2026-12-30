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
from .fixes_list import FixesList
from .log_entry import LogEntry
from .log_list import LogList



BINDING: str          = "<Control>m"
PANEL_HEIGHT: int     = 220
FINDINGS_SHARE: float = 0.66



class PartagazPanel(Gtk.Box):
    """
        Diagnostics tab: Lists findings, worst on top, and fixes for the selected
            one beside them. Enter or double click goes to a finding or applies
            a fix. Left and Right, or Tab, switch between the lists.
        Log tab: Lists what happened, newest at the bottom.

        Control + Left and Right switch tabs. Escape closes.
    """

    def __init__(self):
        super(PartagazPanel, self).__init__()

        self._on_select: callable     = None
        self._on_close: callable      = None
        self._findings: list[Finding] = []
        self._unseen: int             = 0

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
        self.connect("key-press-event", self._on_key_press)
        self.connect("key-release-event", self._on_key_release)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        header          = Gtk.Box()
        self.title_lbl  = Gtk.Label(label = "No diagnostics found...")
        self.clear_bttn = Gtk.Button(label = "Clear")
        self.hide_bttn  = Gtk.Button(label = "X")

        self.stack      = Gtk.Stack()
        switcher        = Gtk.StackSwitcher()
        self.log_list   = LogList()

        self.scroll_win = Gtk.ScrolledWindow()
        # Severity, color, message, origin, location, tooltip, Finding
        self.store      = Gtk.ListStore(str, str, str, str, str, str, object)
        self.tree_view  = Gtk.TreeView(model = self.store)

        self.paned      = Gtk.Paned()
        fixes_box       = Gtk.Box(orientation = Gtk.Orientation.VERTICAL)
        fixes_lbl       = Gtk.Label(label = "Fixes")
        self.fixes_list = FixesList()

        self.title_lbl.set_xalign(0.0)
        self.title_lbl.set_ellipsize(Pango.EllipsizeMode.END)

        self.tree_view.set_tooltip_column(5)
        self.tree_view.set_search_column(2)
        self.tree_view.append_column( self._create_column("Severity", 0) )
        self.tree_view.append_column( self._create_column("Message", 2, True) )
        self.tree_view.append_column( self._create_column("Found By", 3) )
        self.tree_view.append_column( self._create_column("Location", 4) )

        self.scroll_win.add(self.tree_view)

        fixes_lbl.set_xalign(0.0)
        fixes_lbl.set_margin_start(5)
        fixes_box.add(fixes_lbl)
        fixes_box.add(self.fixes_list)

        self.paned.pack1(self.scroll_win, True, False)
        self.paned.pack2(fixes_box, True, False)

        self.stack.add_titled(self.log_list, "log", "Log")
        self.stack.add_titled(self.paned, "diagnostics", "Diagnostics")
        # Note: Set as it would otherwise expand since the fixes do.
        self.stack.set_vexpand(False)
        self.stack.set_size_request(-1, PANEL_HEIGHT)
        switcher.set_stack(self.stack)

        header.pack_start(switcher, False, False, 0)
        header.pack_start(self.title_lbl, True, True, 5)
        header.pack_start(self.clear_bttn, False, False, 0)
        header.pack_start(self.hide_bttn, False, False, 0)

        self.add(header)
        self.add(self.stack)

        self._setup_widget_signals()

        header.show_all()
        self.clear_bttn.hide()
        self.stack.show_all()
        # Note: Gtk would start on the first tab.
        self.stack.set_visible_child(self.paned)

    def _setup_widget_signals(self):
        self.hide_bttn.connect("clicked", lambda widget: self.close())
        self.clear_bttn.connect("clicked", lambda widget: self.log_list.clear())
        self.stack.connect("notify::visible-child", self._on_tab_changed)

        # Note: Gtk's lists use Left and Right too, and get them before us.
        for widget in [self.tree_view, self.fixes_list.list_box, self.log_list.tree_view]:
            widget.connect("key-press-event", self._on_key_press)

        self.tree_view.connect("row-activated", self._on_row_activated)
        self.tree_view.get_selection().connect("changed", self._on_selection_changed)
        self.paned.connect("size-allocate", self._on_paned_allocate)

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

    def _on_selection_changed(self, selection):
        self._update_fixes()

    def _on_tab_changed(self, stack, param):
        self.clear_bttn.set_visible( self._is_log_shown() )
        if not self.is_visible(): return

        self._show_tab()

    def _on_key_press(self, widget, eve) -> bool:
        pressed    = eve.state & Gtk.accelerator_get_default_mod_mask()
        is_control = pressed == Gdk.ModifierType.CONTROL_MASK
        is_plain   = not pressed and not self._is_log_shown()

        match eve.keyval:
            case Gdk.KEY_Escape:
                self.close()
            case Gdk.KEY_Left | Gdk.KEY_Right if is_control:
                self._switch_tab()
            case Gdk.KEY_Left if is_plain:
                self.tree_view.grab_focus()
            case Gdk.KEY_Right if is_plain:
                # Note: Would otherwise go back to the first fix.
                if self.tree_view.is_focus(): self.fixes_list.focus()
            case Gdk.KEY_Tab | Gdk.KEY_ISO_Left_Tab:
                # Note: Gtk would go from the findings to the editor, skipping the fixes.
                if not is_control: self._switch_list()
            case _:
                return False

        return True

    def _on_key_release(self, widget, eve) -> bool:
        # Note: The editor toggles us on release too, so closing on press would
        #       have it get the release and open us again.
        keyval, modifiers = Gtk.accelerator_parse(BINDING)
        pressed           = eve.state & Gtk.accelerator_get_default_mod_mask()
        if not Gdk.keyval_to_lower(eve.keyval) == keyval or not pressed == modifiers:
            return False

        self.close()
        return True

    def _is_log_shown(self) -> bool:
        return self.stack.get_visible_child() is self.log_list

    def _switch_tab(self):
        self.stack.set_visible_child(
            self.paned if self._is_log_shown() else self.log_list
        )

    def _show_tab(self):
        if self._is_log_shown():
            self._set_unseen(0)
            self.log_list.focus()
            return

        self._select( self._get_selected_index() or 0 )
        self._update_fixes()
        self.tree_view.grab_focus()

    def _set_unseen(self, count: int):
        self._unseen = count
        title        = f"Log ({count})" if count else "Log"
        self.stack.child_set_property(self.log_list, "title", title)

    def _switch_list(self):
        if self._is_log_shown(): return

        if self.tree_view.is_focus():
            self.fixes_list.focus()
            return

        self.tree_view.grab_focus()

    def _on_paned_allocate(self, paned, allocation):
        paned.disconnect_by_func(self._on_paned_allocate)
        GLib.idle_add( paned.set_position, int(allocation.width * FINDINGS_SHARE) )

    def set_callbacks(self, on_select: callable, on_close: callable):
        self._on_select = on_select
        self._on_close  = on_close

    def toggle(self):
        self.close() if self.is_visible() else self.open()

    def open(self):
        self.show()
        self._show_tab()

    def close(self):
        self.hide()

        self.fixes_list.show_for(None)
        self._on_close()

    def add_entry(self, entry: LogEntry):
        self.log_list.add_entry(entry)

        if not entry.is_problem: return
        if self.is_visible() and self._is_log_shown(): return
        self._set_unseen(self._unseen + 1)

    def show_message(self, message: str):
        self.title_lbl.set_text(message)

    def show_findings(self, findings: list[Finding], reported: set[tuple[str, str]]):
        """ 'reported' has the source and uri of what was reported on since. """
        self.show_message( self._get_summary(findings) )

        selected = self._get_selected()
        if not findings == self._findings:
            self._replace_findings(findings)

        # Note: A new report means the text changed, so listed fixes are outdated.
        current = self._get_selected()
        if current == selected and not self._is_reported(current, reported): return
        self._update_fixes()

    def _is_reported(self, finding: Finding, reported: set[tuple[str, str]]) -> bool:
        return bool(finding) and (finding.source, finding.uri) in reported

    def _replace_findings(self, findings: list[Finding]):
        selected       = self._get_selected()
        index          = self._get_selected_index()
        selection      = self.tree_view.get_selection()
        adjustment     = self.scroll_win.get_vadjustment()
        position       = adjustment.get_value()
        self._findings = findings

        selection.handler_block_by_func(self._on_selection_changed)
        self.store.clear()
        for finding in findings:
            self.store.append( self._to_row(finding) )

        # Note: Servers resend as one types, which must not lose the user's place.
        #       If it's gone then go on with what took its place.
        if selected in findings:
            self._select( findings.index(selected) )
        elif selected or self.is_visible():
            self._select(index or 0)

        selection.handler_unblock_by_func(self._on_selection_changed)
        GLib.idle_add(adjustment.set_value, position)

    def _update_fixes(self):
        if not self.is_visible() or self._is_log_shown(): return
        self.fixes_list.show_for( self._get_selected() )

    def _select(self, index: int):
        if not len(self.store): return

        # Note: Unlike selecting, this also has the arrow keys go on from there.
        path = Gtk.TreePath( min(index, len(self.store) - 1) )
        self.tree_view.set_cursor(path, None, False)

    def _get_selected_index(self) -> int:
        model, itr = self.tree_view.get_selection().get_selected()
        return model.get_path(itr).get_indices()[0] if itr else None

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
