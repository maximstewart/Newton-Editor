# Python imports

# Lib imports
import gi

gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from .dto import Theme



class ThemeMenu(Gtk.MenuItem):
    """ Lists the themes in the editor's right click menu, without a current one if it's off. """

    def __init__(self, themes: list[Theme], current: Theme):
        super(ThemeMenu, self).__init__(label = "Syntax Theme")

        self._themes: list[Theme] = themes
        self._current: Theme      = current
        self._set_theme: callable = None
        self._set_on: callable    = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()

        self.show_all()


    def _setup_styling(self):
        ...

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        menu  = Gtk.Menu()
        group = None
        for theme in [None, *self._themes]:
            item  = Gtk.RadioMenuItem(label = theme.name if theme else "Off", group = group)
            group = group or item

            item.set_active(theme is self._current)
            # Note: Connected last, as setting it above would count as picking it.
            item.connect("toggled", self._on_toggled, theme)
            menu.append(item)

        self.set_submenu(menu)

    def set_callbacks(self, set_theme: callable, set_on: callable):
        self._set_theme = set_theme
        self._set_on    = set_on

    def _on_toggled(self, item: Gtk.RadioMenuItem, theme: Theme):
        # Note: The one that was active before tells of it too.
        if not item.get_active(): return

        self._set_theme(theme) if theme else self._set_on(False)
