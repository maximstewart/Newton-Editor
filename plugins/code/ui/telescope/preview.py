# Python imports
import os

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import GtkSource

# Application imports



MAX_FILE_SIZE: int   = 2 * 1024 * 1024
MAX_LINE_LENGTH: int = 500
SHOW_DELAY: int      = 50



class Preview(Gtk.ScrolledWindow):
    """ Shows a copy of the selected file, so nothing can be changed by accident. """

    def __init__(self):
        super(Preview, self).__init__()

        self._timeout_id: int      = None
        self._get_buffer: callable = None
        self._shown: tuple         = None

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
        self.buffer = GtkSource.Buffer()
        self.view   = GtkSource.View.new_with_buffer(self.buffer)

        self.view.get_style_context().add_class("source-view")
        self.view.set_editable(False)
        self.view.set_cursor_visible(False)
        self.view.set_can_focus(False)
        self.view.set_monospace(True)
        self.view.set_tab_width(4)
        self.view.set_show_line_numbers(True)

        self.add(self.view)

    def set_callback(self, get_buffer: callable):
        """ Gets an item and returns the buffer of its file if that is loaded. """
        self._get_buffer = get_buffer

    def set_style_scheme(self, scheme: GtkSource.StyleScheme):
        self.buffer.set_style_scheme(scheme)

    def show_item(self, item: dict):
        # Note: Holding an arrow key would otherwise load every file on the way.
        self._clear_timeout()
        self._timeout_id = GLib.timeout_add(SHOW_DELAY, self._show_item, item)

    def clear(self):
        """ Also forgets the text, as the file may differ the next time. """
        self._clear_timeout()
        self._set_text("")
        self._shown = None

    def tear_down(self):
        self._clear_timeout()
        self.destroy()

    def _show_item(self, item: dict) -> bool:
        self._timeout_id = None
        shown            = (item.get("path"), item.get("buffer"))

        if not shown == self._shown:
            self._set_text( self._get_text(item) )
            self.buffer.set_language( self._get_language(item) )
            self._shown = shown

        line = item.get("line")
        itr  = self.buffer.get_iter_at_line(line or 0)

        self.buffer.place_cursor(itr)
        self.view.set_highlight_current_line(line is not None)
        # Note: By a mark, as positions are only known once the text is laid out.
        self.view.scroll_to_mark(self.buffer.get_insert(), 0.0, True, 0.0, 0.3)

        return False

    def _set_text(self, text: str):
        self.buffer.begin_not_undoable_action()
        self.buffer.set_text(text)
        self.buffer.end_not_undoable_action()

    def _get_text(self, item: dict) -> str:
        buffer = self._get_buffer(item)
        if buffer:
            text = buffer.get_text(*buffer.get_bounds(), True)
        elif item.get("path"):
            text = self._read( item["path"] )
        else:
            return ""

        # Note: Very long lines, as in minified files, freeze the view.
        return "\n".join( line[:MAX_LINE_LENGTH] for line in text.split("\n") )

    def _read(self, path: str) -> str:
        try:
            if not os.path.isfile(path): return "Not a file anymore..."
            if os.path.getsize(path) > MAX_FILE_SIZE: return "Too big to show..."

            with open(path, "rb") as file:
                data = file.read()
        except OSError as e:
            return f"Couldn't read it: {e.strerror}"

        if b"\0" in data: return "Not a text file..."
        return data.decode(errors = "replace").replace("\r\n", "\n")

    def _get_language(self, item: dict) -> GtkSource.Language:
        buffer = self._get_buffer(item)
        if buffer: return buffer.get_language()
        if not item.get("path"): return

        manager = GtkSource.LanguageManager.get_default()
        name    = os.path.basename( item["path"] )
        return manager.guess_language(name.encode(errors = "replace").decode(), None)

    def _clear_timeout(self):
        if self._timeout_id is None: return

        GLib.source_remove(self._timeout_id)
        self._timeout_id = None
