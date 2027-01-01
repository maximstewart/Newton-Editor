# Python imports
import os
import re

# Lib imports

# Application imports
from ..dto import (
    ClassInfo, FileSymbols, NameUse, Symbol, Target, CLASS, GLOBAL, LIBRARY, MEMBER, MODULE,
    TYPE, UNKNOWN
)
from ..resolver import Resolver, get_chain



# Note: The text up to a part of a module's name: 'from ..base.' and 'import os.'
FROM: re.Pattern   = re.compile(r"^\s*from\s+([\w.]*)$")
IMPORT: re.Pattern = re.compile(r"^\s*import\s+(?:.*,\s*)?((?:\w+\.)*)$")
# Note: The module that names are imported from, if it's all on one line.
NAMES: re.Pattern  = re.compile(r"^\s*from\s+([\w.]+)\s+import\b")
# Note: Packages can import from each other.
MAX_STEPS: int     = 10



class NameResolver(Resolver):
    """ Finds out what a name stands for, and where that is defined. """

    def find(self, use: NameUse) -> Target:
        """ For everything that isn't a function's own, such as its parameters. """
        target = self._find_defined_at(use) or self._find_module_part(use)
        if target: return target

        if use.callee:      return self._find_argument(use)
        if use.is_member(): return self._find_member(use)

        return self._find_name(use)

    def find_subclasses(self, info: ClassInfo) -> list[ClassInfo]:
        """ Also those that are based on it through others. """
        found = []
        queue = [info]
        while queue:
            base = queue.pop(0)
            for item in self._find_children(base):
                if item is info or any( item is known for known in found ): continue

                found.append(item)
                queue.append(item)

        return found

    def find_members(self, name: str, info: ClassInfo = None) -> list[Target]:
        """ All members with the name. With a class, only those of classes based on it. """
        classes = self.find_subclasses(info) if info else [
            item for file in self._index.get_files() for item in file.classes
        ]
        return [ self._to_member(item, name) for item in classes if name in item.members ]

    def find_globals(self, name: str) -> list[Target]:
        """ What files have with the name, whether they're imported or not. """
        return [
            self._to_target(file.symbols[name], file) for file in self._index.get_files()
            if name in file.symbols
        ]

    def to_type(self, info: ClassInfo) -> Target:
        return Target(TYPE, info.name, info.path, info.line, info.column, info)

    def _find_children(self, base: ClassInfo) -> list[ClassInfo]:
        found = []
        names = { base.name, os.path.basename(base.path) }

        for file in self._index.get_files():
            for item in file.classes:
                for written in item.bases:
                    last   = written.split(".")[-1]
                    origin = file.imports.get( last, ("", last) )[1]
                    # Note: Quicker than to look up what each class is based on.
                    if not written in names and not origin in names: continue
                    if not self._find_class(written, file) is base:  continue

                    found.append(item)
                    break

        return found

    def _find_defined_at(self, use: NameUse) -> Target:
        """ If the name is where it's defined. """
        place = (use.line, use.column)

        symbol = self._file.symbols.get(use.name)
        if symbol and (symbol.line, symbol.column) == place:
            return self._to_target(symbol, self._file)

        for info in self._file.classes:
            symbol = info.members.get(use.name)
            if symbol and (symbol.line, symbol.column) == place:
                return self._to_member(info, use.name)

            # Note: Those in functions aren't the file's.
            if info.name == use.name and (info.line, info.column) == place:
                return self.to_type(info)

    def _find_module_part(self, use: NameUse) -> Target:
        """ If it's in the name of a module that's being imported. """
        if not self._index.reader.needs_imports:
            # Note: Java's packages are in front of the class: 'import shop.base.Base'.
            return self._find_name(use) if use.before.lstrip().startswith("import ") else None

        found = FROM.match(use.before) or IMPORT.match(use.before)
        if not found: return None

        file = self._find_module(f"{found[1]}{use.name}", self._file)
        return self._to_module(file, use.name) if file else Target(LIBRARY, use.name)

    def _find_argument(self, use: NameUse) -> Target:
        """ Arguments can be for what a class has, if that is what gets called. """
        chain = [ part.strip() for part in use.callee.split(".") ]
        if not all( re.fullmatch(r"\w+(?:\(\))?", part) for part in chain ):
            return Target(LIBRARY, use.name)

        *modules, name = chain
        before         = ".".join([*modules, ""]) if modules else ""
        called         = NameUse(name, use.line, before = before)
        found          = self.find(called)
        if not found.kind == TYPE: return Target(LIBRARY, use.name)

        owner = self.find_member_owner(found.info, use.name)
        return self._to_member(owner, use.name) if owner else Target(LIBRARY, use.name)

    def _find_member(self, use: NameUse) -> Target:
        chain   = get_chain(use.before)
        unknown = Target(name = use.name, is_member = True)
        if not chain: return unknown

        if len(chain) == 1 and chain[0] in self._index.reader.super_names:
            family = self.get_family(self._owner)[1:] if self._owner else []
            owner  = next( (item for item in family if use.name in item.members), None )
            return self._to_member(owner, use.name) if owner else unknown

        info = self._resolve(chain)
        if info:
            owner = self.find_member_owner(info, use.name)
            if owner: return self._to_member(owner, use.name)

            unknown.info = info
            return unknown

        return self._find_in_modules(use, chain) or unknown

    def _find_in_modules(self, use: NameUse, chain: list[str]) -> Target:
        """ If what's in front of the name is a module: 'os.path.join'. """
        scope = self._file.get_scope_at(use.line)
        if not chain[0] in self._file.imports or scope and chain[0] in scope.types: return None

        module, origin = self._file.imports[ chain[0] ]
        path           = self._join(module, origin)
        file           = self._find_module(path, self._file)
        for part in chain[1:]:
            path = self._join(path, part)
            file = self._find_module(path, self._file)

        if file: return self._find_in_file(use.name, file)

        # Note: It can also be a variable of a module, which could be anything.
        return Target(LIBRARY, use.name) if self._is_library(module) else None

    def _find_name(self, use: NameUse) -> Target:
        reader = self._index.reader
        scopes = self._file.get_scopes_at(use.line)
        # Note: The function that it names starts there, but isn't what it's in.
        if use.is_naming: scopes = [ scope for scope in scopes if scope.start < use.line ]

        if self._owner:
            if reader.has_implicit_self:
                owner = self.find_member_owner(self._owner, use.name)
                if owner: return self._to_member(owner, use.name)
            elif not scopes and use.name in self._owner.members:
                return self._to_member(self._owner, use.name)

        found = self._find_own(use.name, self._file)
        if found: return found

        # Note: The name that it has over there: 'from .base import Base as Parent'.
        origin = self._find_origin(use)
        if origin: return origin

        info = self._find_class(use.name, self._file)
        if info: return self.to_type(info)

        return Target(name = use.name)

    def _find_origin(self, use: NameUse) -> Target:
        for module, name in self._file.imports.values():
            if not name == use.name or not reads_import(use.before): continue

            file = self._find_module(module, self._file)
            return self._find_in_file(name, file) if file else Target(LIBRARY, name)

    def _find_in_file(self, name: str, file: FileSymbols, steps: int = 0) -> Target:
        """ Also what it imports itself, and the files of packages. """
        found = self._find_own(name, file, steps)
        if found: return found

        other = self._find_submodule(name, file)
        return self._to_module(other, name) if other else Target(name = name)

    def _find_own(self, name: str, file: FileSymbols, steps: int = 0) -> Target:
        if name in file.symbols: return self._to_target(file.symbols[name], file)

        if name in file.imports and steps < MAX_STEPS:
            module, origin = file.imports[name]
            other          = self._find_module(module, file)
            found          = None

            if not origin:
                found = self._to_module(other, name) if other else None
            elif other and not other is file:
                found = self._find_in_file(origin, other, steps + 1)
                if not found.path: found = None

            if not found and origin:
                # Note: Packages don't have to import the files that are in them.
                other = self._find_module( self._join(module, origin), file )
                found = self._to_module(other, name) if other else None

            if found: return found

            # Note: Java's are always classes.
            info = self._find_class(name, file)
            if info: return self.to_type(info)

            return Target(LIBRARY if self._is_library(module) else UNKNOWN, name)

        for module in file.wildcards if steps < MAX_STEPS else []:
            other = self._find_module(module, file)
            found = self._find_in_file(name, other, steps + 1) if other else None
            if found and found.path: return found

        return None

    def _find_submodule(self, name: str, file: FileSymbols) -> FileSymbols:
        if not os.path.basename(file.path).startswith("__init__."): return None

        folder = os.path.dirname(file.path)
        return next( (
            item for item in self._index.get_modules(name)
            if folder in ( os.path.dirname(item.path), os.path.dirname( os.path.dirname(item.path) ) )
        ), None )

    def _find_module(self, name: str, file: FileSymbols) -> FileSymbols:
        """ By how a file imports it, such as '..dto.spot'. """
        parts  = [ part for part in name.split(".") if part ]
        levels = len(name) - len( name.lstrip(".") )
        if not levels and not parts: return None

        folder = os.path.dirname(file.path)
        for _ in range(levels - 1): folder = os.path.dirname(folder)

        if levels:
            path = os.path.join(folder, *parts)
            end  = self._index.reader.extension
            return self._index.get_file(f"{path}{end}") \
                or self._index.get_file( os.path.join(path, f"__init__{end}") )

        found = [
            item for item in self._index.get_modules(parts[-1])
            if get_module_parts(item.path)[-len(parts):] == parts
        ]
        return max(
            found, key = lambda item: len( os.path.commonpath([item.path, file.path]) ), default = None
        )

    def _is_library(self, module: str) -> bool:
        first = module.split(".")[0]
        return bool(first) and not self._index.has_module(first)

    def _join(self, module: str, name: str) -> str:
        if not module or not name: return module or name
        return f"{module}{name}" if module.endswith(".") else f"{module}.{name}"

    def _to_target(self, symbol: Symbol, file: FileSymbols) -> Target:
        place = (symbol.line, symbol.column)
        if symbol.kind == CLASS:
            for info in file.classes:
                if (info.line, info.column) == place and info.name == symbol.name:
                    return self.to_type(info)

        return Target(GLOBAL, symbol.name, file.path, *place)

    def _to_member(self, info: ClassInfo, name: str) -> Target:
        symbol = info.members[name]
        target = self._to_target( symbol, self._get_file(info) )
        if target.kind == TYPE: return target

        return Target(MEMBER, name, info.path, symbol.line, symbol.column, info)

    def _to_module(self, file: FileSymbols, name: str) -> Target:
        return Target(MODULE, name, file.path)



def reads_import(before: str) -> bool:
    """ If the name after it is one that's imported. They can be on lines of their own. """
    return bool( NAMES.match(before) ) or not before.strip() or before.rstrip().endswith(",")

def get_module_parts(path: str) -> list[str]:
    parts = os.path.splitext(path)[0].split(os.sep)
    return parts[:-1] if parts[-1] == "__init__" else parts
