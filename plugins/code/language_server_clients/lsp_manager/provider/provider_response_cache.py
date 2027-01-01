# Python imports

# Lib imports
import gi
gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from libs.event_factory import Code_Event_Types

from core.widgets.code.completion_providers.provider_response_cache_base import ProviderResponseCacheBase

from ..dto import Spot
from ..word import get_spot
from .matching import get_matches



class ProviderResponseCache(ProviderResponseCacheBase):
    """
        Thin bridge between the plugin and Gtk.
        The plugin writes with 'set_items' and 'clear' while
        the Provider only reads through 'filter_with_context'.

        The items are for one word, so there are none for any other.
    """

    def __init__(self):
        super(ProviderResponseCache, self).__init__()

        self.matchers: dict[str, dict] = {}
        self._spot: Spot               = None


    def set_spot(self, spot: Spot):
        """ Which word the next items are for. """
        self._spot = spot

    def set_items(self, items: list[dict]):
        items         = sorted( items, key = lambda item: item.get("sort") or item["label"] )
        self.matchers = { item["label"]: item for item in items }

    def clear(self):
        self._spot    = None
        self.matchers = {}

    # Note: The completion controller calls these on every provider.
    #       File syncing is done by the LSP Manager so there is nothing to do.
    def process_file_load(self, event: Code_Event_Types.AddedNewFileEvent):
        ...

    def process_file_close(self, event: Code_Event_Types.RemovedFileEvent):
        ...

    def process_file_save(self, event: Code_Event_Types.SavedFileEvent):
        ...

    def process_file_text_inserted(self, event: Code_Event_Types.TextInsertedEvent):
        ...

    def process_file_delete_range(self, event: Code_Event_Types.DeleteRangeEvent):
        ...

    def filter(self, word: str) -> list[dict]:
        return []

    def filter_with_context(self, context: GtkSource.CompletionContext) -> list[dict]:
        itr  = self.get_iter_correctly(context)
        spot = get_spot( itr.get_buffer(), itr )
        if not spot.is_same_word(self._spot): return []

        matches = get_matches( self.matchers.values(), spot.prefix )
        # Note: It's typed already, and Enter would take it instead of adding a line.
        if len(matches) == 1 and matches[0]["text"] == spot.prefix: return []

        return matches
