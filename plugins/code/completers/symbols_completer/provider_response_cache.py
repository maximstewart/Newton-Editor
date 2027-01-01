# Python imports
import os

# Lib imports
import gi
gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from libs.event_factory import Code_Event_Types

from core.widgets.code.completion_providers.provider_response_cache_base import ProviderResponseCacheBase

from .dto import ClassInfo, FileSymbols, Spot, Symbol
from .index import Indexes, ProjectIndex
from .matching import get_matches
from .readers import ReaderException
from .resolver import Resolver, get_chain
from .word import get_spot



# Note: Of the whole project, which can have thousands.
MAX_PROJECT_SYMBOLS: int = 50
MIN_PROJECT_LETTERS: int = 2
# Note: Less letters are in nearly every name.
MIN_LOOSE_LETTERS: int   = 3
# Note: For the name that's still missing after a dot, as the code can't be read without.
PLACEHOLDER: str         = "x"



class ProviderResponseCache(ProviderResponseCacheBase):
    """ What's listed at the cursor. """

    def __init__(self, indexes: Indexes):
        super(ProviderResponseCache, self).__init__()

        self._indexes: Indexes         = indexes
        self._get_file: callable       = None

        # Note: Both are for one word, and stay the same while it's typed.
        self._spot: Spot               = None
        self._groups: list[list[dict]] = []


    def set_file_callback(self, get_file: callable):
        """ Tells which file a buffer is of. """
        self._get_file = get_file

    def handle_change(self, buffer):
        """ Something was edited, so the list is outdated unless it was only its own word. """
        if not self._spot: return

        spot = get_spot( buffer.get_iter_at_mark( buffer.get_insert() ) )
        if not spot.is_same_word(self._spot): self._spot = None

    def process_file_load(self, event: Code_Event_Types.AddedNewFileEvent):
        self._indexes.prepare(event.file)

    def process_file_close(self, event: Code_Event_Types.RemovedFileEvent):
        self._spot = None

    def process_file_save(self, event: Code_Event_Types.SavedFileEvent):
        self._indexes.read_again(event.file)

    def process_file_text_inserted(self, event: Code_Event_Types.TextInsertedEvent):
        ...

    def process_file_delete_range(self, event: Code_Event_Types.DeleteRangeEvent):
        ...

    def filter(self, word: str) -> list[dict]:
        return []

    def filter_with_context(self, context: GtkSource.CompletionContext) -> list[dict]:
        itr   = self.get_iter_correctly(context)
        spot  = get_spot(itr)
        file  = self._get_file(spot.buffer)
        index = self._indexes.get(file)
        if not index: return []

        chain = get_chain(spot.before)
        if not chain and not self._is_name_wanted(spot, index): return []

        if not spot.is_same_word(self._spot):
            self._groups = self._collect(file, spot, chain)
            self._spot   = spot

        own, project  = self._groups
        first, others = get_matches(own, spot.prefix)
        if len(spot.prefix) >= MIN_PROJECT_LETTERS:
            more, loose = get_matches(project, spot.prefix)
            first      += more[:MAX_PROJECT_SYMBOLS]
            if len(spot.prefix) >= MIN_LOOSE_LETTERS:
                others += loose[:max( 0, MAX_PROJECT_SYMBOLS - len(more) )]

        entries = first + others

        # Note: It's typed already, and Enter would take it instead of adding a line.
        if len(entries) == 1 and entries[0]["text"] == spot.prefix: return []

        return entries

    def _is_name_wanted(self, spot: Spot, index: ProjectIndex) -> bool:
        """ For a word that isn't after a dot. """
        if not spot.prefix or spot.prefix[0].isdigit(): return False
        if spot.prefix in index.reader.keywords:        return False

        before = spot.before.rstrip()
        if before.endswith("."): return False

        words = before.split()
        return not words or not words[-1] in index.reader.naming_words

    def _collect(self, file, spot: Spot, chain: list[str]) -> list[list[dict]]:
        """ Returns what's the most likely, and what the rest of the project has. """
        index = self._indexes.get(file)
        try:
            symbols = index.reader.read( file.fpath, self._get_text(spot) )
        except ReaderException as e:
            self._indexes.report( str(e) )
            return [ [], [] ]

        resolver = Resolver(index, symbols, spot.line)
        if chain:
            return [ self._to_member_entries( index, resolver.get_members(chain) ), [] ]

        own = []
        if index.reader.has_implicit_self and resolver.owner:
            own = self._to_member_entries( index, resolver.list_members(resolver.owner) )

        own    += self._to_entries(index, symbols)
        names   = { entry["text"] for entry in own }
        project = {}
        for other in index.get_files():
            if other.path == symbols.path: continue

            for entry in self._to_entries(index, other):
                if not entry["text"] in names: project.setdefault(entry["text"], entry)

        return [ own, sorted( project.values(), key = lambda entry: entry["text"].casefold() ) ]

    def _get_text(self, spot: Spot) -> str:
        """ With a name at the cursor, even if there's none yet. """
        buffer     = spot.buffer
        start, end = buffer.get_bounds()
        cursor     = buffer.get_iter_at_line_offset( spot.line, spot.column + len(spot.prefix) )
        name       = "" if spot.prefix else PLACEHOLDER

        return buffer.get_text(start, cursor, True) + name + buffer.get_text(cursor, end, True)

    def _to_member_entries(
        self, index: ProjectIndex, members: list[tuple[ClassInfo, Symbol]]
    ) -> list[dict]:
        return [
            self._to_entry( symbol, f"{info.name}, {os.path.relpath(info.path, index.root)}" )
            for info, symbol in members
        ]

    def _to_entries(self, index: ProjectIndex, file: FileSymbols) -> list[dict]:
        place = os.path.relpath(file.path, index.root)
        return [
            self._to_entry(symbol, place) for symbol in sorted(
                file.symbols.values(),
                key = lambda item: (item.name.startswith("_"), item.name.casefold())
            )
        ]

    def _to_entry(self, symbol: Symbol, place: str) -> dict:
        return { "label": symbol.label, "text": symbol.name, "info": place }
