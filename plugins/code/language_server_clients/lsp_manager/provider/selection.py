# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports



# Note: Of the popup's model. Rows with the name of a provider can't be selected.
LABEL: int     = 0
IS_HEADER: int = 6



class Selection:
    """
        The entry that's selected in the completion popup. GtkSource starts at the first
        one each time that the popup is opened, and has no way to get or set it.
    """

    def get(self) -> str:
        """ Returns the label, or an empty text if the user didn't move to another one. """
        tree_view = self._find_list()
        if not tree_view: return ""

        model, itr = tree_view.get_selection().get_selected()
        first      = next( (row for row in model if not row[IS_HEADER]), None )
        if not itr or model[itr].path == first.path: return ""

        return model[itr][LABEL]

    def restore(self, label: str):
        tree_view = self._find_list() if label else None
        if not tree_view: return

        for row in tree_view.get_model():
            if row[IS_HEADER] or not row[LABEL] == label: continue

            tree_view.get_selection().select_path(row.path)
            tree_view.scroll_to_cell(row.path)
            return

    def _find_list(self) -> Gtk.TreeView:
        for window in Gtk.Window.list_toplevels():
            if not type(window).__name__ == "CompletionInfo" or not window.get_visible(): continue

            found = self._find_in(window)
            if found: return found

    def _find_in(self, widget) -> Gtk.TreeView:
        if isinstance(widget, Gtk.TreeView): return widget
        if not isinstance(widget, Gtk.Container): return None

        for child in widget.get_children():
            found = self._find_in(child)
            if found: return found
