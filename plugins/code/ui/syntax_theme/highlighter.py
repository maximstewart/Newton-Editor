# Python imports

# Lib imports
import gi

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import GtkSource
from gi.repository import Pango

# Application imports
from .dto import Look
from .syntax import Code, Grammars, Ranges



# Note: Before Gtk works out heights of lines and draws, so nothing is seen without colors.
UPDATE_PRIORITY: int = Gdk.PRIORITY_REDRAW - 10
# Note: How much to color at once, in bytes.
VISIBLE_SIZE: int    = 64 * 1024
STEP_SIZE: int       = 4 * 1024
# Note: Files that are larger than this are left to GtkSource, as typing would get slow.
MAX_SIZE: int        = 2 * 1024 * 1024
TAG_PREFIX: str      = "syntax-theme:"



class Highlighter:
    """ Colors the code of one buffer, what's visible first and the rest in small steps. """

    def __init__(self, buffer: GtkSource.Buffer, grammars: Grammars):
        super(Highlighter, self).__init__()

        self.buffer: GtkSource.Buffer     = buffer

        self._grammars: Grammars          = grammars
        self._grammar                     = None
        self._code: Code                  = None
        self._look: Look                  = None
        self._pending: Ranges             = Ranges()
        self._tags: dict[str, Gtk.TextTag] = {}
        self._handler_ids: list[int]      = []
        self._has_changed: bool           = False
        self._update_id: int              = 0
        self._step_id: int                = 0
        self._get_views: callable         = None


    def set_views_callback(self, get_views: callable):
        """ Gets the buffer, and returns the views that show it. """
        self._get_views = get_views

    def open(self, look: Look):
        self._look        = look
        self._handler_ids = [
            self.buffer.connect("changed", self._on_changed),
            self.buffer.connect("notify::language", self._on_language_set),
            self.buffer.connect("notify::style-scheme", self._on_scheme_set)
        ]

        self._load_grammar()

    def close(self):
        for handler_id in self._handler_ids: self.buffer.disconnect(handler_id)

        self._handler_ids = []
        self._stop()

    def set_look(self, look: Look):
        self._look = look
        for name, tag in self._tags.items(): self._set_style(tag, name)

        self._set_scheme()

    def queue_update(self, *args):
        """ For when other parts can be visible now. """
        if self._update_id or not self._code:            return
        if not self._has_changed and not self._pending: return

        self._update_id = GLib.idle_add(self._update, priority = UPDATE_PRIORITY)

    def reload(self):
        """ For when there could be a grammar now. """
        if not self._grammar: self._load_grammar()

    def _on_changed(self, buffer):
        # Note: The size only matters if there is a grammar for it.
        if self._grammar and not bool(self._code) == self._is_small():
            self._start()
            return

        self._has_changed = True
        self.queue_update()

    def _on_language_set(self, buffer, param):
        self._load_grammar()

    def _on_scheme_set(self, buffer, param):
        # Note: The core sets the one for files that we don't color, as it doesn't know.
        self._set_scheme()

    def _load_grammar(self):
        language = self.buffer.get_language()
        grammar  = self._grammars.find( language.get_id() ) if language else None
        if grammar and grammar is self._grammar: return

        self._grammar = grammar
        self._start()

    def _start(self):
        self._stop()
        if self._grammar and self._is_small():
            self._code        = Code(self._grammar, self._grammars)
            self._has_changed = True

        self._set_scheme()
        self.queue_update()

    def _stop(self):
        for source_id in [self._update_id, self._step_id]:
            if source_id: GLib.source_remove(source_id)

        # Note: That also takes them out of the text.
        for tag in self._tags.values(): self.buffer.get_tag_table().remove(tag)

        self._update_id   = 0
        self._step_id     = 0
        self._code        = None
        self._has_changed = False
        self._tags        = {}
        self._pending.clear()

    def _is_small(self) -> bool:
        return self.buffer.get_char_count() <= MAX_SIZE

    def _set_scheme(self):
        scheme = self._look.plain_scheme if self._code else self._look.scheme
        if not self.buffer.get_style_scheme() == scheme: self.buffer.set_style_scheme(scheme)

    def _update(self) -> bool:
        self._update_id = 0
        if self._has_changed: self._read()

        for view in self._get_views(self.buffer):
            for part in self._pending.take( *self._get_visible(view) ): self._color(*part)

        if self._pending and not self._step_id:
            self._step_id = GLib.idle_add(self._step, priority = GLib.PRIORITY_LOW)

        return False

    def _read(self):
        self._has_changed = False
        # Note: With what stands for images and such, as they count as a character too.
        edit, parts = self._code.set_text(
            self.buffer.get_slice(*self.buffer.get_bounds(), True)
        )

        self._pending.apply(edit)
        for part in parts: self._pending.add(*part)

    def _step(self) -> bool:
        # Note: Where things are isn't known until it has been read again.
        if self._has_changed or not self._pending:
            self._step_id = 0
            return False

        start, end = self._pending.get_first()
        end        = min( end, self._code.align(start + STEP_SIZE) )
        for part in self._pending.take(start, end): self._color(*part)

        return True

    def _get_visible(self, view) -> tuple[int, int]:
        area         = view.get_visible_rect()
        start_itr, _ = view.get_line_at_y(area.y)
        end_itr, _   = view.get_line_at_y(area.y + area.height)
        if not end_itr.ends_line(): end_itr.forward_to_line_end()

        start = self._code.to_bytes( start_itr.get_offset() )
        end   = self._code.to_bytes( end_itr.get_offset() )
        return start, min( end, self._code.align(start + VISIBLE_SIZE) )

    def _color(self, start: int, end: int):
        start_itr = self.buffer.get_iter_at_offset( self._code.to_offset(start) )
        end_itr   = self.buffer.get_iter_at_offset( self._code.to_offset(end) )
        for tag in self._tags.values(): self.buffer.remove_tag(tag, start_itr, end_itr)

        for part_start, part_end, name in self._code.get_styles(start, end):
            self.buffer.apply_tag(
                self._get_tag(name),
                self.buffer.get_iter_at_offset(part_start),
                self.buffer.get_iter_at_offset(part_end)
            )

    def _get_tag(self, name: str) -> Gtk.TextTag:
        if name in self._tags: return self._tags[name]

        tag = self.buffer.create_tag(f"{TAG_PREFIX}{name}")
        # Note: The lowest, so that search results and others stay on top.
        tag.set_priority(0)
        self._set_style(tag, name)

        self._tags[name] = tag
        return tag

    def _set_style(self, tag: Gtk.TextTag, name: str):
        style = self._look.theme.styles.get(name, {})

        tag.set_property("foreground", style.get("color"))
        tag.set_property("weight", Pango.Weight.BOLD if style.get("bold") else Pango.Weight.NORMAL)
        tag.set_property("style", Pango.Style.ITALIC if style.get("italic") else Pango.Style.NORMAL)
        # Note: Gtk works out heights of lines again if these are set, so only if needed.
        tag.set_property("weight-set", bool( style.get("bold") ))
        tag.set_property("style-set", bool( style.get("italic") ))
