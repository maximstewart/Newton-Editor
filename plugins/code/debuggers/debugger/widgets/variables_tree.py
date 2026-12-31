# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import Variable, VariableCallbacks



MAX_VALUE: int  = 500
TYPE_WIDTH: int = 18
WATCHES: str    = "Watches"



class VariablesTree(Gtk.ScrolledWindow):
    """
        What was evaluated, the watches, and the variables of the picked frame.
        What's inside of one loads as it's opened. Enter or double click changes
        a value.
    """

    def __init__(self):
        super(VariablesTree, self).__init__()

        self._callbacks: VariableCallbacks     = None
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
        self.tree_view.connect("row-activated", self._on_row_activated)
        self.tree_view.connect("button-press-event", self._on_button_press)
        self.tree_view.connect("key-press-event", self._on_key_press)

        self.value_renderer.connect("editing-started", self._on_editing_started)
        self.value_renderer.connect("editing-canceled", self._on_editing_canceled)
        self.value_renderer.connect("edited", self._on_edited)

    def _create_column(
        self, title: str, column_id: int, is_expanding: bool = False
    ) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText()
        column   = Gtk.TreeViewColumn(title, renderer, text = column_id)

        if is_expanding:
            renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
            self.value_renderer = renderer
        elif title == "Type":
            # Note: Those of C++ can be hundreds of characters long.
            renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
            renderer.set_property("width-chars", TYPE_WIDTH)

        column.set_expand(is_expanding)
        column.set_resizable(True)

        return column

    def set_callbacks(self, callbacks: VariableCallbacks):
        self._callbacks = callbacks

    def show_scopes(self, scopes: list[Variable], watches: list[str], result: Variable):
        """ 'result' is what the user evaluated last, or None. """
        self._position = self.get_vadjustment().get_value()

        self.clear()
        if result:  self._add(None, result)
        rows = self._add_watches(watches) if watches else {}

        for index, scope in enumerate(scopes):
            itr = self._add(None, scope)

            # Note: Not every server tells which ones are local.
            is_shown = scope.is_local or index == 0 and not scope.is_expensive
            if self._expanded.get( (scope.name,), is_shown ): self._expand(itr)

        # Note: Last, as the variables of the frame matter the most.
        for expression, row in rows.items():
            self._callbacks.evaluate(
                expression, lambda variable, row = row: self._show_watch(row, variable)
            )

    def clear(self):
        self._is_updating = True
        self.store.clear()
        self._is_updating = False

    def _add_watches(self, watches: list[str]) -> dict[str, Gtk.TreeRowReference]:
        rows   = {}
        parent = self._add( None, Variable(name = WATCHES) )

        for expression in watches:
            itr = self._add(
                parent, Variable(name = expression, expression = expression, is_watch = True)
            )
            rows[expression] = Gtk.TreeRowReference.new( self.store, self.store.get_path(itr) )

        if self._expanded.get( (WATCHES,), True ): self._expand(parent)

        return rows

    def _show_watch(self, row: Gtk.TreeRowReference, variable: Variable):
        if not row.valid(): return

        variable.is_watch = True
        itr               = self.store.get_iter( row.get_path() )

        self._fill(itr, variable)
        if self._expanded.get( self._get_names(itr) ) and variable.reference: self._expand(itr)

    def _add(self, parent: Gtk.TreeIter, variable: Variable) -> Gtk.TreeIter:
        itr = self.store.append(parent)
        self._fill(itr, variable)

        return itr

    def _fill(self, itr: Gtk.TreeIter, variable: Variable):
        value   = variable.value[:MAX_VALUE]
        tooltip = "\n".join( text for text in [variable.type, value or variable.name] if text )

        self.store[itr] = [
            variable.name,
            value.replace("\n", " "),
            variable.type,
            GLib.markup_escape_text(tooltip),
            variable
        ]

        # Note: Gtk only lets the user open rows that have something inside.
        if variable.reference: self.store.append(itr, [ "Loading...", "", "", "", None ])

    def _expand(self, itr: Gtk.TreeIter):
        self.tree_view.expand_row( self.store.get_path(itr), False )

    def _on_row_expanded(self, tree_view, itr: Gtk.TreeIter, path: Gtk.TreePath):
        self._expanded[ self._get_names(itr) ] = True

        child = self.store.iter_children(itr)
        if not child or self.store[child][4]: return

        # Note: Rows can be gone by the time that they load.
        row = Gtk.TreeRowReference.new(self.store, path)
        self._callbacks.get_variables(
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

        for variable in variables:
            self._add(parent, variable)

        if not variables:
            self.store.append(parent, [ "Nothing", "", "", "", None ])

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

    def _get_selected(self) -> Variable:
        """ Returns None for rows that are only there to tell something. """
        model, itr = self.tree_view.get_selection().get_selected()
        return model[itr][4] if itr else None

    def _edit_value(self):
        variable = self._get_selected()
        if not variable or not (variable.container or variable.expression): return

        path, column = self.tree_view.get_cursor()

        # Note: Else a single click would edit, once it's selected.
        self.value_renderer.set_property("editable", True)
        self.tree_view.set_cursor( path, self.tree_view.get_column(1), True )

    def _on_row_activated(self, tree_view, path: Gtk.TreePath, column):
        # Note: Queued as Gtk still handles the click.
        GLib.idle_add(self._edit_value)

    def _on_editing_started(self, renderer, entry, path: str):
        variable = self.store[path][4]
        if variable and isinstance(entry, Gtk.Entry): entry.set_text(variable.value)

    def _on_editing_canceled(self, renderer):
        renderer.set_property("editable", False)

    def _on_edited(self, renderer, path: str, text: str):
        renderer.set_property("editable", False)

        variable = self.store[path][4]
        if variable and not text == variable.value: self._callbacks.set_value(variable, text)

    def _on_key_press(self, tree_view, eve) -> bool:
        variable = self._get_selected()
        if not eve.keyval == Gdk.KEY_Delete:     return False
        if not variable or not variable.is_watch: return False

        self._callbacks.on_unwatch(variable.name)
        return True

    def _on_button_press(self, tree_view, eve) -> bool:
        if not eve.button == 3: return False

        place = tree_view.get_path_at_pos( int(eve.x), int(eve.y) )
        if not place: return False

        tree_view.set_cursor(place[0], None, False)
        variable = self._get_selected()
        if not variable: return False

        menu = self._create_menu(variable)
        if menu.get_children(): menu.popup_at_pointer(eve)

        return True

    def _create_menu(self, variable: Variable) -> Gtk.Menu:
        menu    = Gtk.Menu()
        actions = {}

        if variable.container or variable.expression:
            actions["Change Value"] = self._edit_value
        if variable.value:
            actions["Copy Value"]   = lambda: self._copy(variable.value)
        if variable.is_watch:
            actions["Remove Watch"] = lambda: self._callbacks.on_unwatch(variable.name)
        elif variable.expression:
            actions["Watch"]        = lambda: self._callbacks.on_watch(variable.expression)

        for title, action in actions.items():
            item = Gtk.MenuItem(label = title)
            item.connect("activate", lambda widget, action = action: action())
            menu.add(item)

        # Note: Has it stay for as long as it's shown.
        menu.attach_to_widget(self.tree_view)
        menu.connect("selection-done", lambda widget: widget.destroy())
        menu.show_all()

        return menu

    def _copy(self, text: str):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)
