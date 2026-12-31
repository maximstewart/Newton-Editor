# Python imports
import os
import re

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import OutputRow
from ..substitution import LineChange



MAX_ROWS: int   = 5000
MAX_PLACE: int  = 48
MAX_TEXT: int   = 160
MAX_ROW: int    = 1000
# Note: How much to keep before the first match in lines that are too long.
BEFORE: int     = 40

ERROR: str      = "#e06c75"
OLD: str        = "#e06c75"
NEW: str        = "#98c379"
COLORS          = re.compile("</?span[^>]*>")



class OutputList(Gtk.ScrolledWindow):
    """ What commands had to say, newest at the bottom. Matches can be opened. """

    def __init__(self):
        super(OutputList, self).__init__()

        self._on_open: callable = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_hexpand(True)
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        # Markup, item
        self.store     = Gtk.ListStore(str, object)
        self.tree_view = Gtk.TreeView(model = self.store)
        renderer       = Gtk.CellRendererText(
            family = "Monospace", ellipsize = Pango.EllipsizeMode.END, ypad = 1
        )

        column         = Gtk.TreeViewColumn("", renderer)

        column.set_cell_data_func(renderer, self._show_row)
        self.tree_view.append_column(column)
        self.tree_view.set_headers_visible(False)
        self.tree_view.set_enable_search(False)
        # Note: Saves Gtk from measuring each row.
        renderer.set_fixed_height_from_font(1)

        self.add(self.tree_view)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.tree_view.connect("row-activated", self._on_row_activated)

    def _show_row(self, column, renderer, model, itr, data):
        markup = model[itr][0]
        # Note: Our colors can be hard to read on the theme's color for it.
        if self.tree_view.get_selection().iter_is_selected(itr):
            markup = COLORS.sub("", markup)

        renderer.set_property("markup", markup)

    def _on_row_activated(self, tree_view, path: Gtk.TreePath, column):
        item = self.store[path][1]
        if item: self._on_open(item)

    def set_callback(self, on_open: callable):
        """ Gets the item of a match, as 'FileOpener' takes it. """
        self._on_open = on_open

    def clear(self):
        self.store.clear()

    def add_command(self, text: str):
        self._add([ OutputRow(f"<b>:{self._escape(text)}</b>") ])

    def add_message(self, text: str):
        self._add([ OutputRow(f"  {self._escape(text)}") ])

    def add_messages(self, texts: list[str]):
        self._add([
            OutputRow(f"  {self._escape(text[:MAX_ROW])}") for text in texts[-MAX_ROWS:]
        ])

    def add_error(self, text: str):
        self._add([ OutputRow(f"  <span foreground='{ERROR}'>{self._escape(text)}</span>") ])

    def add_changes(self, root: str, changes: list[tuple[str, LineChange]]):
        """ Takes the path of the file, and what changes, for each line. """
        places = [
            self._shorten_place(f"{os.path.relpath(path, root)}:{change.line + 1}")
            for path, change in changes
        ]
        width  = max( map(len, places), default = 0 )

        self._add([
            OutputRow(
                f"  {self._escape( place.ljust(width) )}  {self._to_markup(change)}",
                {
                    "path":   path,
                    "line":   change.line,
                    "column": change.edits[0][0] - change.start
                }
            ) for place, (path, change) in zip(places, changes)
        ])

    def _add(self, rows: list[OutputRow]):
        for row in rows:
            self.store.append([ row.markup, row.item ])

        while len(self.store) > MAX_ROWS:
            self.store.remove( self.store.get_iter_first() )

        if not rows: return

        # Note: Queued as rows only get their height after being added.
        GLib.idle_add(self._scroll_to_end)

    def _scroll_to_end(self) -> bool:
        if len(self.store):
            self.tree_view.scroll_to_cell( Gtk.TreePath( len(self.store) - 1 ) )

        return False

    def _shorten_place(self, place: str) -> str:
        return place if len(place) <= MAX_PLACE else f"…{place[1 - MAX_PLACE:]}"

    def _to_markup(self, change: LineChange) -> str:
        """ The line before and after, with what's replaced in color. """
        first = change.edits[0][0] - change.start
        begin = first - BEFORE if len(change.text) > MAX_TEXT and first > BEFORE else 0
        # Note: Spaces that the line starts with only take room.
        begin = begin or len(change.text) - len( change.text.lstrip() )
        begin = min(begin, first)

        old   = []
        new   = []
        end   = begin
        for start, next_end, text in change.edits:
            start    -= change.start
            next_end -= change.start
            # Note: What's further along can't be seen anyway.
            if start - begin > MAX_TEXT: break

            same = self._escape( change.text[end:start] )
            old += [ same, self._color(change.text[start:next_end], OLD) ]
            new += [ same, self._color(text, NEW) ]
            end  = next_end

        rest = self._escape( change.text[end:max(end, begin + MAX_TEXT)] )
        return "".join([ *old, rest, "  →  ", *new, rest ])

    def _color(self, text: str, color: str) -> str:
        if not text: return ""
        return f"<span foreground='{color}'>{self._escape( text[:MAX_TEXT] )}</span>"

    def _escape(self, text: str) -> str:
        # Note: Rows are one line each, and Gtk doesn't take most control characters.
        text = text.replace("\n", "⏎").replace("\t", "    ")
        return GLib.markup_escape_text(
            "".join( char if char.isprintable() else "·" for char in text )
        )
