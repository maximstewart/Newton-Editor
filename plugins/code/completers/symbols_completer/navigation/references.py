# Python imports

# Lib imports

# Application imports
from ..dto import ClassInfo, FileSymbols, NameUse, Place, Source, Target, GLOBAL, MEMBER, TYPE, UNKNOWN
from ..index import ProjectIndex
from .file_names import FileNames
from .name_resolver import NameResolver



class References:
    """ Goes through files for what is the same as a target, or could be. """

    def __init__(self, index: ProjectIndex, target: Target):
        super(References, self).__init__()

        self._index: ProjectIndex = index
        self._target: Target      = target
        # Note: The classes that the target's class is based on, and also those that are
        #       based on it. All of them have the same member.
        self._bases: set[tuple]   = set()
        self._related: set[tuple] = set()

        self._find_related()


    def find(self, source: Source) -> list[Place]:
        file   = source.file
        places = []
        # Note: The file can have given it another name.
        names  = { self._target.name } | {
            name for name, (_, origin) in file.imports.items() if origin == self._target.name
        }

        for name in names:
            found = FileNames(self._index.reader, source, name)
            for use in found.uses:
                is_same = self._is_same(file, found, use)
                if is_same is False: continue

                places.append(
                    Place( file.path, use.line, use.column, len(name), bool(is_same) )
                )

        return places

    def _find_related(self):
        info = self._target.info
        if not info: return

        file          = self._index.get_file(info.path)
        resolver      = NameResolver(self._index, file, info.line)
        self._bases   = { get_key(item) for item in resolver.get_family(info) }
        self._related = self._bases | { get_key(item) for item in resolver.find_subclasses(info) }

    def _is_same(self, file: FileSymbols, names: FileNames, use: NameUse) -> bool | None:
        """ Returns None if it can't be told. """
        if names.get_scope(use): return False

        found  = NameResolver(self._index, file, use.line).find(use)
        target = self._target
        if target.kind == UNKNOWN:
            is_possible = found.is_member or found.kind == MEMBER if target.is_member \
                else found.kind in (UNKNOWN, GLOBAL) and not found.is_member

            return None if is_possible else False

        if found.path and found.is_same(target): return True
        if target.kind == MEMBER and found.kind == MEMBER: return get_key(found.info) in self._related
        if not found.kind == UNKNOWN: return False

        return None if self._is_possible(file, found) else False

    def _is_possible(self, file: FileSymbols, found: Target) -> bool:
        target = self._target

        if found.is_member:
            # Note: Only classes based on the known one can have it then.
            if found.info: return get_key(found.info) in self._bases
            return target.kind == MEMBER or target.kind == TYPE and self._is_inner()

        reader = self._index.reader
        if reader.has_implicit_self: return True

        return not target.kind == MEMBER and ( bool(file.wildcards) or not reader.needs_imports )

    def _is_inner(self) -> bool:
        """ If the class is in another one. """
        file = self._index.get_file(self._target.path)
        return not self._target.name in file.symbols



def get_key(info: ClassInfo) -> tuple:
    """ Files can be read again in the meantime, which makes other objects. """
    return info.path, info.name, info.line
