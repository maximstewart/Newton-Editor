# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Pango', '1.0')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import Commit



class CommitList(Gtk.ScrolledWindow):
    """ The commits of a file, newest first. Never has the focus. """

    def __init__(self):
        super(CommitList, self).__init__()

        self._on_select: callable = None
        self._selected_id: int    = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_vexpand(True)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        # Markup, tooltip, commit
        self.store     = Gtk.ListStore(str, str, object)
        self.tree_view = Gtk.TreeView(model = self.store)
        renderer       = Gtk.CellRendererText(ellipsize = Pango.EllipsizeMode.END)
        column         = Gtk.TreeViewColumn("", renderer, markup = 0)

        column.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        column.set_expand(True)

        self.tree_view.append_column(column)
        self.tree_view.set_tooltip_column(1)
        self.tree_view.set_headers_visible(False)
        self.tree_view.set_can_focus(False)
        self.tree_view.set_enable_search(False)
        # Note: Keeps it fast with a lot of rows.
        self.tree_view.set_fixed_height_mode(True)

        self.add(self.tree_view)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self._selected_id = self.tree_view.get_selection().connect(
            "changed", self._on_selection_changed
        )

    def _on_selection_changed(self, selection):
        commit = self.get_selected()
        if commit: self._on_select(commit)

    def set_callback(self, on_select: callable):
        """ Gets the commit. """
        self._on_select = on_select

    def show_commits(self, commits: list[Commit], selected: int = 0):
        """ Selects none for None. """
        # Note: Clearing would select each row once, as the one before it goes away.
        selection = self.tree_view.get_selection()
        with selection.handler_block(self._selected_id): self.store.clear()

        for commit in commits:
            self.store.append([ self._to_markup(commit), self._to_tooltip(commit), commit ])

        if commits and selected is not None: self._select(selected)

    def get_selected(self) -> Commit:
        model, itr = self.tree_view.get_selection().get_selected()
        return model[itr][2] if itr else None

    def move(self, step: int):
        """ Goes around at the ends, unless it's more than a row. """
        count      = len(self.store)
        model, itr = self.tree_view.get_selection().get_selected()
        if not itr:
            if count: self._select(0)
            return

        index = model.get_path(itr).get_indices()[0] + step
        self._select( index % count if abs(step) == 1 else max(0, min(index, count - 1)) )

    def _select(self, index: int):
        path = Gtk.TreePath.new_from_indices([index])

        self.tree_view.get_selection().select_path(path)
        self.tree_view.scroll_to_cell(path, None, False, 0, 0)

    def _to_markup(self, commit: Commit) -> str:
        title = GLib.markup_escape_text( commit.get_title() )
        if commit.is_uncommitted: return f"<i>{title}</i>"

        return f"<tt>{commit.short_id}</tt>  {title}"

    def _to_tooltip(self, commit: Commit) -> str:
        if commit.is_uncommitted: return "What's in the editor, and not in the last commit"

        return GLib.markup_escape_text(
            f"Commit: {commit.id}\n{commit.get_origin()}\n\n{commit.message}"
        )
