# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from ..dto import Adapter, Configuration



class ConfigurationForm(Gtk.Grid):
    """ Edits a configuration. Changes go into it right away. """

    def __init__(self):
        super(ConfigurationForm, self).__init__()

        self._configuration: Configuration = None
        self._entries: dict[str, any]      = {}
        # Note: How to start a program so that it can be attached to, by language.
        self._helps: dict[str, str]        = {}
        self._is_updating: bool            = False
        self._on_changed: callable         = None
        self._on_browse: callable          = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_row_spacing(6)
        self.set_column_spacing(8)
        self.set_border_width(10)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.adapters    = Gtk.ComboBoxText()
        self.environment = Gtk.TextView()
        self.browse_bttn = Gtk.Button(label = "Browse...")
        scroll_win       = Gtk.ScrolledWindow(shadow_type = Gtk.ShadowType.IN)

        # Note: Keeps 'Tab' for getting to the next field.
        self.environment.set_accepts_tab(False)
        self.environment.set_monospace(True)
        scroll_win.set_vexpand(True)
        scroll_win.add(self.environment)

        self._add_row("Name", self._create_entry("name", ""))
        self._add_row("Language", self.adapters)
        self._add_row("Attach to", self._create_entry("address", ""))
        self._add_row("Program", self._create_entry("program", "In the project, or a full path"))
        self._add_row("Arguments", self._create_entry("arguments", "--name \"two words\""))
        self._add_row("Folder", self._create_entry("folder", "The project's, if left empty"))
        self._add_row("Build command", self._create_entry("build", "Runs first, if there is one"))
        self._add_row("Environment", scroll_win)

        self.environment.set_tooltip_text("One NAME=value per line")
        self.attach_next_to(
            self.browse_bttn, self._entries["program"], Gtk.PositionType.RIGHT, 1, 1
        )

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.adapters.connect("changed", self._on_field_changed)
        self.environment.get_buffer().connect("changed", self._on_field_changed)
        self.browse_bttn.connect("clicked", self._on_browse_clicked)

        for entry in self._entries.values():
            entry.connect("changed", self._on_field_changed)

    def _create_entry(self, name: str, hint: str) -> Gtk.Entry:
        entry = Gtk.Entry(hexpand = True)
        entry.set_placeholder_text(hint)
        self._entries[name] = entry

        return entry

    def _add_row(self, title: str, widget: Gtk.Widget):
        row = len( self.get_children() ) // 2

        self.attach( Gtk.Label(label = title, xalign = 0.0), 0, row, 1, 1 )
        self.attach( widget, 1, row, 1 if title == "Program" else 2, 1 )

    def _update_fields(self):
        """ Greys out what doesn't matter to a program that runs already. """
        address     = self._entries["address"]
        is_attached = bool( address.get_text().strip() )
        help_text   = self._helps.get(self.adapters.get_active_id(), "")

        # Note: One that's there already can still be removed.
        address.set_sensitive( bool(help_text) or is_attached )
        address.set_placeholder_text(
            "localhost:5678, if it runs already" if help_text else "Not possible for this language"
        )
        address.set_tooltip_text(help_text or None)

        for widget in [
            self._entries["program"], self._entries["arguments"], self._entries["folder"],
            self._entries["build"], self.environment, self.browse_bttn
        ]:
            widget.set_sensitive(not is_attached)

    def set_callbacks(self, on_changed: callable, on_browse: callable):
        """ 'on_browse' lets the user pick the program. """
        self._on_changed = on_changed
        self._on_browse  = on_browse

    def set_adapters(self, adapters: list[Adapter]):
        self._is_updating = True
        self._helps       = {
            adapter.name: adapter.get("attach_help", "") for adapter in adapters
        }

        self.adapters.remove_all()
        for adapter in adapters:
            self.adapters.append(adapter.name, adapter.title)

        self._is_updating = False

    def show_configuration(self, configuration: Configuration):
        """ 'None' empties the form. """
        self._configuration = configuration
        self._is_updating   = True
        shown               = configuration or Configuration()

        for name, entry in self._entries.items():
            entry.set_text( getattr(shown, name) )

        self.environment.get_buffer().set_text(shown.environment)
        self.adapters.set_active_id(shown.adapter)
        self.set_sensitive( bool(configuration) )
        self._update_fields()

        self._is_updating = False

    def set_program(self, path: str):
        self._entries["program"].set_text(path)

    def focus(self):
        self._entries["name"].grab_focus()

    def _on_browse_clicked(self, widget):
        self._on_browse()

    def _on_field_changed(self, widget):
        if self._is_updating or not self._configuration: return

        for name, entry in self._entries.items():
            setattr( self._configuration, name, entry.get_text() )

        buffer                          = self.environment.get_buffer()
        self._configuration.environment = buffer.get_text(*buffer.get_bounds(), True)
        # Note: Kept if the plugin of its language isn't loaded.
        self._configuration.adapter     = \
            self.adapters.get_active_id() or self._configuration.adapter

        self._update_fields()
        self._on_changed()
