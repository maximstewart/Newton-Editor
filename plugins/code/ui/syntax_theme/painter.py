# Python imports

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from .dto import Look
from .highlighter import Highlighter
from .syntax import Grammars



class Painter:
    """ Gives the views and their files the theme, and the one from the settings back. """

    def __init__(self):
        super(Painter, self).__init__()

        self.look: Look                                       = None

        self._grammars: Grammars                              = Grammars()
        self._views: dict[GtkSource.View, list[tuple]]        = {}
        self._highlighters: dict[GtkSource.Buffer, Highlighter] = {}


    def set_look(self, look: Look):
        self.look = look
        for view in self._views:                        view.syntax_theme = look.scheme
        for highlighter in self._highlighters.values(): highlighter.set_look(look)

    def add_view(self, view: GtkSource.View):
        if view in self._views: return

        vadjustment       = view.get_vadjustment()
        view.syntax_theme = self.look.scheme
        self._views[view] = [
            ( view, view.connect("notify::buffer", self._on_buffer_set) ),
            ( vadjustment, vadjustment.connect("value-changed", self._on_scrolled, view) ),
            ( vadjustment, vadjustment.connect("changed", self._on_scrolled, view) )
        ]

        self._on_buffer_set(view)

    def remove_view(self, view: GtkSource.View):
        for widget, handler_id in self._views.pop(view, []): widget.disconnect(handler_id)

    def remove_buffer(self, buffer: GtkSource.Buffer):
        highlighter = self._highlighters.pop(buffer, None)
        if highlighter: highlighter.close()

    def reload(self):
        """ Looks for grammars again, for files that don't have any. """
        for highlighter in self._highlighters.values(): highlighter.reload()

    def close(self, buffers: list[GtkSource.Buffer]):
        """ Gets all that are open, as some could have our style without being shown yet. """
        # Note: It's closed already then, or nothing was shown yet.
        if not self._views: return

        scheme = None
        for view in list(self._views):
            scheme            = self._get_own_scheme(view)
            view.syntax_theme = scheme
            self.remove_view(view)

        for buffer in { *buffers, *self._highlighters }:
            self.remove_buffer(buffer)
            buffer.set_style_scheme(scheme)

    def _get_own_scheme(self, view: GtkSource.View) -> GtkSource.StyleScheme:
        return view.style_scheme_manager.get_scheme(settings_manager.settings.theming.syntax_theme)

    def _get_views(self, buffer: GtkSource.Buffer) -> list[GtkSource.View]:
        return [ view for view in self._views if view.get_buffer() == buffer and view.get_mapped() ]

    def _on_buffer_set(self, view: GtkSource.View, param = None):
        buffer = view.get_buffer()
        if buffer in self._highlighters:
            self._highlighters[buffer].queue_update()
            return

        highlighter = Highlighter(buffer, self._grammars)
        highlighter.set_views_callback(self._get_views)
        highlighter.open(self.look)

        self._highlighters[buffer] = highlighter

    def _on_scrolled(self, vadjustment, view: GtkSource.View):
        highlighter = self._highlighters.get( view.get_buffer() )
        if highlighter: highlighter.queue_update()
