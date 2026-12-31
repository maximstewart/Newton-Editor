# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from .client_page import ClientPage
from .client_tab import ClientTab



class ClientTabs(Gtk.Notebook):
    """ A tab at the left for each language client that's loaded. """

    def __init__(self):
        super(ClientTabs, self).__init__()

        self._pages: dict[str, ClientPage] = {}
        self._create_view: callable        = None
        self._remove_view: callable        = None
        self._on_start: callable           = None
        self._on_stop: callable            = None
        self._on_forget: callable          = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_tab_pos(Gtk.PositionType.LEFT)
        self.set_scrollable(True)
        self.set_vexpand(True)
        self.set_hexpand(True)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        ...

    def set_view_callbacks(self, create_view: callable, remove_view: callable):
        """ 'create_view' returns a scrolled window and the source view in it. """
        self._create_view = create_view
        self._remove_view = remove_view

    def set_callbacks(self, on_start: callable, on_stop: callable, on_forget: callable):
        """
            All get the language's id. 'on_forget' also gets the path of the
            project to remove from its history.
        """
        self._on_start  = on_start
        self._on_stop   = on_stop
        self._on_forget = on_forget

    def get_page(self, lang_id: str) -> ClientPage:
        return self._pages.get(lang_id)

    def add_client(self, lang_id: str, lang_config: str):
        self.remove_client(lang_id)

        page = ClientPage(lang_id, lang_config)

        page.set_callbacks(self._on_start, self._on_stop, self._on_forget)
        page.set_source_view( *self._create_view() )
        page.show()

        self._pages[lang_id] = page
        self.append_page( page, ClientTab(lang_id) )

    def remove_client(self, lang_id: str):
        page = self._pages.pop(lang_id, None)
        if not page: return

        self._remove_view(page.source_view)
        self.remove_page( self.page_num(page) )
        page.destroy()

    def remove_all(self):
        for lang_id in list(self._pages):
            self.remove_client(lang_id)

    def set_status(self, lang_id: str, status: str, detail: str, is_active: bool):
        # Note: A client is still stopping when its plugin gets unloaded.
        page = self.get_page(lang_id)
        if not page: return

        page.set_status(status, detail, is_active)
        self.get_tab_label(page).set_status(status)
