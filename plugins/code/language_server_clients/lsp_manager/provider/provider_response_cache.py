# Python imports

# Lib imports
import gi
gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from libs.event_factory import Code_Event_Types

from core.widgets.code.completion_providers.provider_response_cache_base import ProviderResponseCacheBase



class ProviderResponseCache(ProviderResponseCacheBase):
    """
        Thin bridge between the plugin and Gtk.
        The plugin writes with 'set_items' and 'clear' while
        the Provider only reads through 'filter_with_context'.
    """

    def __init__(self):
        super(ProviderResponseCache, self).__init__()

        self.matchers: dict[str, dict] = {}


    def set_items(self, items: list[dict]):
        self.matchers = { item["label"]: item for item in items }

    def clear(self):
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
        return list( self.matchers.values() )
