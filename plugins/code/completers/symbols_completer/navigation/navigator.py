# Python imports
import time

from pathlib import Path

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import FileSymbols, Place, PlaceQuery, Source, SymbolQuery, Target, MODULE
from ..index import Indexes, ProjectIndex, TextSearch
from ..readers import ReaderException
from .definitions import Definitions
from .file_names import FileNames
from .name_resolver import NameResolver
from .references import References
from .symbol_lists import SymbolLists



DEFINITION: str      = "definition"
REFERENCES: str      = "references"
IMPLEMENTATIONS: str = "implementations"
# Note: In seconds. How long to read at a time, so that it doesn't get in the way.
READ_TIME: float     = 0.008
CLOSED: str          = "The symbols completer was unloaded"



class Navigator:
    """ Finds where things of the project are, without a language server. """

    def __init__(self, indexes: Indexes):
        super(Navigator, self).__init__()

        self._indexes: Indexes         = indexes
        self._definitions: Definitions = Definitions()
        self._lists: SymbolLists       = SymbolLists()
        self._get_files: callable      = None

        # Note: There's only one at a time, as the user has moved on from others.
        self._query                    = None
        self._idle_id: int             = None


    def set_files_callback(self, get_files: callable):
        """ Returns all open files. """
        self._get_files = get_files

    def can_read(self, file) -> bool:
        return bool( self._indexes.get(file) )

    def find_places(self, query: PlaceQuery) -> str:
        """
            Its 'on_done' gets a list of 'Place', always after this returned.
            Returns the project's folder, or None for files that we can't read.
        """
        return self._start(query, self._find_places)

    def find_symbols(self, query: SymbolQuery) -> str:
        """ Same, but see the query for what it gets. """
        return self._start(query, self._find_symbols)

    def close(self):
        query = self._query
        self._stop()
        if query: query.on_done([], CLOSED)

    def _start(self, query: PlaceQuery | SymbolQuery, find: callable) -> str:
        index = self._indexes.get(query.file)
        if not index: return None

        self._stop()
        self._query = query

        def start() -> bool:
            self._idle_id = None
            # Note: It's the user who asks, so it has to be right.
            index.refresh(is_forced = find == self._find_places)
            index.call_when_read(on_read)

            return False

        def on_read():
            if not self._query is query: return

            try:
                self._put_unsaved(index)
                find(query, index)
            except ReaderException as e:
                self._finish( query, [], str(e) )

        # Note: Who asks gets to know the folder first.
        self._idle_id = GLib.idle_add(start)
        return index.root

    def _stop(self):
        if self._idle_id: GLib.source_remove(self._idle_id)
        self._idle_id = None
        self._query   = None

    def _finish(self, query: PlaceQuery | SymbolQuery, found: list, reason: str = ""):
        if not self._query is query: return

        self._stop()
        query.on_done(found, reason)

    def _put_unsaved(self, index: ProjectIndex):
        """ Has the index know of what's in the editor, as far as that's different. """
        for file in self._get_open_files(index).values():
            if file.buffer.get_modified() or not index.get_file(file.fpath):
                index.put( index.reader.read( file.fpath, self._get_text(file) ) )

    def _get_open_files(self, index: ProjectIndex) -> dict[str, any]:
        return { file.fpath: file for file in self._get_files() if self._indexes.get(file) is index }

    def _get_text(self, file) -> str:
        return file.buffer.get_text(*file.buffer.get_bounds(), True)

    def _find_symbols(self, query: SymbolQuery, index: ProjectIndex):
        found = self._lists.list_project(index, query.query) if query.is_project \
            else self._lists.list_file( index.get_file(query.file.fpath) )

        self._finish(query, found)

    def _find_places(self, query: PlaceQuery, index: ProjectIndex):
        file  = index.get_file(query.file.fpath)
        text  = self._get_text(query.file)
        name  = get_word( text.split("\n")[query.line], query.column )
        names = FileNames( index.reader, Source(file, text), name ) if name else None
        use   = names.get_at(query.line, query.column) if names else None
        if not use:
            self._finish(query, [])
            return

        scope = names.get_scope(use)
        if scope:
            self._finish( query, self._get_own_places(query, names, scope) )
            return

        resolver = NameResolver(index, file, use.line)
        if query.kind == REFERENCES:
            self._find_references( query, index, resolver.find(use) )
            return

        find    = self._definitions.find if query.kind == DEFINITION \
            else self._definitions.find_implementations
        targets = find(resolver, use)
        self._finish( query, sort_places([ self._to_place(target) for target in targets ]) )

    def _get_own_places(self, query: PlaceQuery, names: FileNames, scope) -> list[Place]:
        """ For what belongs to a function, such as its parameters. """
        if query.kind == IMPLEMENTATIONS: return []

        uses = names.get_uses_in(scope)
        if query.kind == DEFINITION:
            uses = [ use for use in uses if use.is_bound or use.is_naming ][:1]

        return [
            Place( query.file.fpath, use.line, use.column, len(use.name) ) for use in uses
        ]

    def _to_place(self, target: Target) -> Place:
        length = 0 if target.kind == MODULE else len(target.name)
        return Place(target.path, target.line, target.column, length)

    def _find_references(self, query: PlaceQuery, index: ProjectIndex, target: Target):
        def on_found(paths: set[str]):
            if not self._query is query: return

            opened = self._get_open_files(index)
            files  = [
                file for file in index.get_files() if file.path in paths or file.path in opened
            ]
            steps  = self._read_files(
                query, self._get_sources(files, opened), References(index, target)
            )
            self._idle_id = GLib.idle_add(self._read_some, steps)

        TextSearch(index.root, index.reader.extension).search(target.name, on_found)

    def _get_sources(self, files: list[FileSymbols], opened: dict[str, any]):
        """ Only reads each once it's needed. """
        for file in files:
            yield Source( file, self._get_text( opened[file.path] ) if file.path in opened
                else self._read_text(file.path) )

    def _read_files(self, query: PlaceQuery, sources, references: References):
        """ Goes on with the next file each time. """
        places = []
        for source in sources:
            places += references.find(source)
            yield

        # Note: This isn't for the loop to stop, as it's what started it.
        self._idle_id = None
        self._finish( query, sort_places(places) )

    def _read_some(self, steps) -> bool:
        end = time.monotonic() + READ_TIME
        while time.monotonic() < end:
            try:
                next(steps)
            except StopIteration:
                return False

        return True

    def _read_text(self, path: str) -> str:
        try:
            return Path(path).read_text(encoding = "UTF-8", errors = "replace")
        except OSError as e:
            logger.debug(f"Couldn't look for names in '{path}': {repr(e)}")
            return ""



def get_word(line: str, column: int) -> str:
    """ The one that the column is in, or right after. """
    start = end = column
    while start > 0 and ( line[start - 1].isalnum() or line[start - 1] == "_" ): start -= 1
    while end < len(line) and ( line[end].isalnum() or line[end] == "_" ): end += 1

    return line[start:end]

def sort_places(places: list[Place]) -> list[Place]:
    """ The sure ones are first. """
    return sorted( places, key = lambda item: (not item.is_sure, item.path, item.line, item.column) )
