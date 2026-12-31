# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import Variable



MAX_VALUE: int     = 500
MAX_VARIABLES: int = 1000



class VariablesTree(Gtk.ScrolledWindow):
    """ Variables of the picked frame. What's inside of one loads as it's opened. """

    def __init__(self):
        super(VariablesTree, self).__init__()

        self._get_variables: callable          = None
        # Note: By the names from the top down, as everything else is new on
        #       every stop.
        self._expanded: dict[tuple[str], bool] = {}
        self._position: float                  = 0.0
        self._is_updating: bool                = False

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
        # Name, value, type, tooltip, Variable or None until it's loaded
        self.store     = Gtk.TreeStore(str, str, str, str, object)
        self.tree_view = Gtk.TreeView(model = self.store)

        self.tree_view.set_tooltip_column(3)
        self.tree_view.set_search_column(0)
        self.tree_view.append_column( self._create_column("Name", 0) )
        self.tree_view.append_column( self._create_column("Value", 1, True) )
        self.tree_view.append_column( self._create_column("Type", 2) )

        self.add(self.tree_view)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.tree_view.connect("row-expanded", self._on_row_expanded)
        self.tree_view.connect("row-collapsed", self._on_row_collapsed)

    def _create_column(
        self, title: str, column_id: int, is_expanding: bool = False
    ) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText()
        column   = Gtk.TreeViewColumn(title, renderer, text = column_id)

        if is_expanding:
            renderer.set_property("ellipsize", Pango.EllipsizeMode.END)

        column.set_expand(is_expanding)
        column.set_resizable(True)

        return column

    def set_callback(self, get_variables: callable):
        """ Gets a reference, and what to call with the variables. """
        self._get_variables = get_variables

    def show_scopes(self, scopes: list[Variable]):
        self._position = self.get_vadjustment().get_value()

        self.clear()
        for index, scope in enumerate(scopes):
            itr = self._add(None, scope)

            is_first = index == 0 and not scope.is_expensive
            if self._expanded.get( (scope.name,), is_first ): self._expand(itr)

    def clear(self):
        self._is_updating = True
        self.store.clear()
        self._is_updating = False

    def _add(self, parent: Gtk.TreeIter, variable: Variable) -> Gtk.TreeIter:
        value   = variable.value[:MAX_VALUE]
        tooltip = "\n".join( text for text in [variable.type, value or variable.name] if text )
        itr     = self.store.append(parent, [
            variable.name,
            value.replace("\n", " "),
            variable.type,
            GLib.markup_escape_text(tooltip),
            variable
        ])

        # Note: Gtk only lets the user open rows that have something inside.
        if variable.reference: self.store.append(itr, [ "Loading...", "", "", "", None ])

        return itr

    def _expand(self, itr: Gtk.TreeIter):
        self.tree_view.expand_row( self.store.get_path(itr), False )

    def _on_row_expanded(self, tree_view, itr: Gtk.TreeIter, path: Gtk.TreePath):
        self._expanded[ self._get_names(itr) ] = True

        child = self.store.iter_children(itr)
        if not child or self.store[child][4]: return

        # Note: Rows can be gone by the time that they load.
        row = Gtk.TreeRowReference.new(self.store, path)
        self._get_variables(
            self.store[itr][4].reference,
            lambda variables: self._show_variables(row, variables)
        )

    def _on_row_collapsed(self, tree_view, itr: Gtk.TreeIter, path: Gtk.TreePath):
        if self._is_updating: return
        self._expanded[ self._get_names(itr) ] = False

    def _show_variables(self, row: Gtk.TreeRowReference, variables: list[Variable]):
        if not row.valid(): return

        parent      = self.store.get_iter( row.get_path() )
        placeholder = self.store.iter_children(parent)
        shown       = variables[:MAX_VARIABLES]

        for variable in shown:
            self._add(parent, variable)

        if not variables:
            self.store.append(parent, [ "Nothing", "", "", "", None ])
        elif len(variables) > len(shown):
            self.store.append(
                parent, [ f"{len(variables) - len(shown)} more...", "", "", "", None ]
            )

        # Note: Last, as Gtk closes a row that has nothing inside.
        self.store.remove(placeholder)

        itr = self.store.iter_children(parent)
        while itr:
            if self._expanded.get( self._get_names(itr) ) and self.store.iter_has_child(itr):
                self._expand(itr)

            itr = self.store.iter_next(itr)

        GLib.idle_add( self.get_vadjustment().set_value, self._position )

    def _get_names(self, itr: Gtk.TreeIter) -> tuple[str]:
        names = []

        while itr:
            names.insert( 0, self.store[itr][0] )
            itr = self.store.iter_parent(itr)

        return tuple(names)
