# Python imports
from os import path
import json

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import GObject
from gi.repository import Gtk
from gi.repository import GtkSource

# Application imports
from ..lsp.config import get_lsp_host_addr, get_lsp_host_port



class ClientForm(Gtk.Grid):
    """ Picks a workspace and language, then asks for a client to be made or closed. """

    __gsignals__ = {
        'create-client':  (GObject.SignalFlags.RUN_LAST, None, (str,)),
        'close-client':   (GObject.SignalFlags.RUN_LAST, None, (str,)),
        'hide-requested': (GObject.SignalFlags.RUN_LAST, None, ())
    }

    def __init__(self):
        super(ClientForm, self).__init__()

        self._USER_HOME: str                 = path.expanduser("~")
        self._client_configs: dict[str, str] = {}
        self._active_clients: set[str]       = set()
        self.source_view                     = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()

        self.show_all()
        self._update_buttons()


    def _setup_styling(self):
        self.set_column_spacing(15)
        self.set_row_spacing(15)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.path_entry = Gtk.SearchEntry()
        self.path_bttn  = Gtk.FileChooserButton.new(
            title  = "Workspace Folder",
            action = Gtk.FileChooserAction.SELECT_FOLDER
        )
        self.combo_box  = Gtk.ComboBoxText()
        self.hide_bttn  = Gtk.Button(label = "X")

        self.address_entry = Gtk.Entry()
        self.port_bttn     = Gtk.SpinButton()
        adjustment         = Gtk.Adjustment(
            value          = get_lsp_host_port(),
            lower          = 1,
            upper          = 65535,
            step_increment = 1,
            page_increment = 10,
            page_size      = 0
        )

        bttn_box         = Gtk.Box()
        self.create_bttn = Gtk.Button(label = "Create Language Client")
        self.close_bttn  = Gtk.Button(label = "Close Language Client")

        self.path_entry.set_can_focus(False)
        self.path_entry.set_placeholder_text("Workspace Folder...")
        self.path_bttn.set_halign(Gtk.Align.FILL)

        self.address_entry.set_placeholder_text("Address...")
        self.address_entry.set_text( get_lsp_host_addr() )
        self.port_bttn.set_adjustment(adjustment)
        self.port_bttn.set_digits(0)  # integers only

        # Note: Visibility is handled by '_update_buttons'.
        self.create_bttn.set_no_show_all(True)
        self.close_bttn.set_no_show_all(True)

        bttn_box.pack_start(self.create_bttn, False, False, 0)
        bttn_box.pack_start(self.close_bttn, False, False, 0)

        self.attach(child = self.path_entry,    left = 0, top = 0, width = 4, height = 1)
        self.attach(child = self.path_bttn,     left = 4, top = 0, width = 1, height = 1)
        self.attach(child = self.combo_box,     left = 5, top = 0, width = 1, height = 1)
        self.attach(child = self.hide_bttn,     left = 6, top = 0, width = 1, height = 1)

        self.attach(child = self.address_entry, left = 0, top = 1, width = 2, height = 1)
        self.attach(child = self.port_bttn,     left = 2, top = 1, width = 2, height = 1)
        self.attach(child = bttn_box,           left = 4, top = 1, width = 3, height = 1)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.path_entry.connect("changed", self._on_path_changed)
        self.path_bttn.connect("file-set", self._on_file_set)
        self.combo_box.connect("changed", self._on_combo_changed)
        self.hide_bttn.connect("clicked", lambda widget: self.emit("hide-requested"))
        self.create_bttn.connect("clicked", self._on_action_clicked, "create-client")
        self.close_bttn.connect("clicked", self._on_action_clicked, "close-client")

    def _on_path_changed(self, widget):
        if not widget.get_text():
            self.path_bttn.unselect_all()

        self._update_config_text()
        self._update_buttons()

    def _on_file_set(self, widget):
        self.path_entry.set_text( widget.get_filename() or "" )

    def _on_combo_changed(self, widget):
        self._update_config_text()
        self._update_buttons()

    def _on_action_clicked(self, widget, signal_name: str):
        lang_id = self.get_lang_id()
        if not lang_id: return

        self.emit(signal_name, lang_id)

    def _update_config_text(self):
        if not self.source_view: return

        workspace_path = self.get_workspace_path() or "{workspace.folder}"
        config         = self._client_configs.get(self.get_lang_id(), "") \
                            .replace("{workspace.folder}", workspace_path) \
                            .replace("{user.home}", self._USER_HOME)

        self.source_view.get_buffer().set_text(config, -1)

    def _update_buttons(self):
        lang_id   = self.get_lang_id()
        is_active = lang_id in self._active_clients
        can_start = bool( lang_id and self.get_workspace_path() )

        self.create_bttn.set_visible(can_start and not is_active)
        self.close_bttn.set_visible(is_active)

    def get_lang_id(self) -> str:
        return self.combo_box.get_active_text() or ""

    def get_workspace_path(self) -> str:
        return self.path_entry.get_text()

    def get_address(self) -> str:
        return self.address_entry.get_text()

    def get_port(self) -> int:
        return self.port_bttn.get_value_as_int()

    def get_init_opts(self) -> dict:
        """ Raises ValueError if the shown config was edited into invalid JSON. """
        buffer = self.source_view.get_buffer()
        text   = buffer.get_text(*buffer.get_bounds(), True)

        return json.loads(text).get("initialization-options", {})

    def set_source_view(self, scrolled_win: Gtk.ScrolledWindow, source_view):
        buffer           = source_view.get_buffer()
        language         = GtkSource.LanguageManager.get_default().get_language("json")
        self.source_view = source_view

        buffer.set_language(language)
        buffer.set_style_scheme(source_view.syntax_theme)

        self.attach(child = scrolled_win, left = 0, top = 2, width = 7, height = 1)
        self._update_config_text()

    def set_client_active(self, lang_id: str, is_active: bool):
        if is_active:
            self._active_clients.add(lang_id)
        else:
            self._active_clients.discard(lang_id)

        self._update_buttons()

    def add_client_listing(self, lang_id: str, lang_config: str):
        is_listed                     = lang_id in self._client_configs
        self._client_configs[lang_id] = lang_config

        if is_listed: return
        self.combo_box.append(lang_id, lang_id)

    def remove_client_listing(self, lang_id: str):
        self._client_configs.pop(lang_id, None)

        for i, row in enumerate( self.combo_box.get_model() ):
            if not row[0] == lang_id: continue

            self.combo_box.remove(i)
            break
