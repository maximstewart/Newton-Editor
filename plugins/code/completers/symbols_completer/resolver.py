# Python imports
import os
import re

# Lib imports

# Application imports
from .dto import ClassInfo, FileSymbols, Symbol, FUNCTION
from .index import ProjectIndex



# Note: Names with dots between, where some can be called with nothing: 'self.get_file().'
CHAIN: re.Pattern = re.compile(r"(?:^|[^\w.)\]\"'$])((?:\w+(?:\(\))?\s*\.\s*)+)$")
SUPER: re.Pattern = re.compile(r"\bsuper\s*\([^()]*\)")



def get_chain(before: str) -> list[str]:
    """ What the word after it belongs to. It's empty if it's too hard to tell. """
    found = CHAIN.search( SUPER.sub("super()", before) )
    if not found: return []

    return [ part.strip() for part in found[1].split(".")[:-1] ]



class Resolver:
    """ Finds out which class of the project something is, going by the code as it's written. """

    def __init__(self, index: ProjectIndex, file: FileSymbols, line: int):
        super(Resolver, self).__init__()

        self._index: ProjectIndex = index
        self._file: FileSymbols   = file
        self._line: int           = line
        self._owner: ClassInfo    = file.get_class_at(line)


    @property
    def owner(self) -> ClassInfo:
        """ The class that the line is in. """
        return self._owner

    def get_members(self, chain: list[str]) -> list[tuple[ClassInfo, Symbol]]:
        """ Of what the chain is, with the class that each comes from. """
        if len(chain) == 1 and chain[0] in self._index.reader.super_names:
            return self._list( self.get_family(self._owner)[1:] ) if self._owner else []

        info = self._resolve(chain)
        return self.list_members(info) if info else []

    def list_members(self, info: ClassInfo) -> list[tuple[ClassInfo, Symbol]]:
        """ The class's own come first, then those of its bases, except if it has the same. """
        return self._list( self.get_family(info) )

    def get_family(self, info: ClassInfo) -> list[ClassInfo]:
        """ With all that it's based on, the nearest first. """
        family = []
        queue  = [info]

        while queue:
            item = queue.pop(0)
            # Note: Code that's being written can have classes based on themselves.
            if any( item is known for known in family ): continue

            family.append(item)
            bases = [ self._find_class( name, self._get_file(item) ) for name in item.bases ]
            queue = [ base for base in bases if base ] + queue

        return family

    def find_member_owner(self, info: ClassInfo, name: str) -> ClassInfo:
        """ The nearest class that has it, of those that a class is based on or itself. """
        return next( (item for item in self.get_family(info) if name in item.members), None )

    def _list(self, family: list[ClassInfo]) -> list[tuple[ClassInfo, Symbol]]:
        found = []
        names = set()

        for owner in family:
            members = [ item for name, item in owner.members.items() if not name in names ]
            members.sort( key = lambda item: (item.name.startswith("_"), item.name.casefold()) )
            names.update(owner.members)
            found += [ (owner, item) for item in members ]

        return found

    def _get_file(self, info: ClassInfo) -> FileSymbols:
        if info.path == self._file.path: return self._file
        return self._index.get_file(info.path) or self._file

    def _resolve(self, chain: list[str]) -> ClassInfo:
        info = self._resolve_first( chain[0] )

        for part in chain[1:]:
            if not info: return None

            # Note: 'Player.new()' in Godot.
            if part == "new()": continue

            owner  = self.find_member_owner( info, part.removesuffix("()") )
            if not owner: return None

            file   = self._get_file(owner)
            symbol = owner.members[ part.removesuffix("()") ]
            info   = self._get_symbol_class(symbol, part, file)

        return info

    def _resolve_first(self, part: str) -> ClassInfo:
        reader = self._index.reader
        name   = part.removesuffix("()")
        scope  = self._file.get_scope_at(self._line)

        if part in reader.self_names:  return self._owner
        if part in reader.super_names: return self._get_base()
        if scope and name in scope.types:
            return self._find_class( scope.types[name], self._file ) if part == name else None

        if reader.has_implicit_self and self._owner:
            owner = self.find_member_owner(self._owner, name)
            if owner:
                return self._get_symbol_class( owner.members[name], part, self._get_file(owner) )

        symbol = self._file.symbols.get(name)
        if symbol: return self._get_symbol_class(symbol, part, self._file)

        return self._find_class(name, self._file)

    def _get_base(self) -> ClassInfo:
        if not self._owner: return None
        return next( iter( self.get_family(self._owner)[1:] ), None )

    def _get_symbol_class(self, symbol: Symbol, part: str, file: FileSymbols) -> ClassInfo:
        if symbol.kind == FUNCTION and not part.endswith("()"): return None
        return self._find_class(symbol.type, file)

    def _find_class(self, written: str, file: FileSymbols) -> ClassInfo:
        """ Which one a file means by a name, that can have its module in front. """
        if not written: return None
        if written.endswith(self._index.reader.extension): return self._find_by_path(written)

        *modules, name = written.split(".")
        module, origin = self._get_import(modules, name, file)
        if not modules:
            own = next( (info for info in file.classes if info.name == name), None )
            if own: return own

        found = self._index.get_classes(origin)
        # Note: The open file is read more often than those on the disk.
        found = [ info for info in found if not info.path == self._file.path ] \
            + [ info for info in self._file.classes if info.name == origin ]
        if not found: return None

        if module:
            parts   = [ part for part in module.replace("/", ".").split(".") if part ]
            matches = [ info for info in found if self._is_in(info, parts) ]
            # Note: It's from a library, which just has the same name for something.
            if not matches and not module.startswith(".") and not self._index.has_module(parts[0]):
                return None

            found = matches or found

        return max( found, key = lambda info: len( os.path.commonpath([info.path, file.path]) ) )

    def _find_by_path(self, name: str) -> ClassInfo:
        """ In Godot each file is a class, which can be used without having a name. """
        files = [ self._file, *self._index.get_files() ]
        return next( (file.classes[0] for file in files if os.path.basename(file.path) == name), None )

    def _get_import(self, modules: list[str], name: str, file: FileSymbols) -> tuple[str, str]:
        """ Returns the module and the name in there. The module is empty if it isn't known. """
        if not modules:
            module, origin = file.imports.get( name, ("", "") )
            return module, origin or name

        module, origin = file.imports.get( modules[0], (modules[0], "") )
        return ".".join( part for part in [module, origin, *modules[1:]] if part ), name

    def _is_in(self, info: ClassInfo, parts: list[str]) -> bool:
        """ In a module, or in a package that it's from. """
        folders = os.path.splitext(info.path)[0].split(os.sep)
        size    = len(parts)

        return any(
            folders[start:start + size] == parts for start in range( len(folders) - size + 1 )
        )
