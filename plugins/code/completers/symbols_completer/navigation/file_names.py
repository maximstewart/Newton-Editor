# Python imports

# Lib imports

# Application imports
from ..dto import FileSymbols, NameUse, Scope, Source
from ..readers import Reader



class FileNames:
    """ All uses of a name in a file, and which of them are a function's own. """

    def __init__(self, reader: Reader, source: Source, name: str):
        super(FileNames, self).__init__()

        self.uses: list[NameUse]  = reader.find_names(source.text, name)

        self._file: FileSymbols   = source.file
        self._scopes: list[Scope] = []

        self._find_scopes()


    def get_at(self, line: int, column: int) -> NameUse:
        for use in self.uses:
            if use.line == line and use.column <= column <= use.column + len(use.name): return use

    def get_scope(self, use: NameUse) -> Scope:
        """ The function that the name belongs to. It's None if it's from elsewhere. """
        if use.is_member() or use.callee: return None
        return next( (scope for scope in self._get_scopes(use) if self._has_scope(scope)), None )

    def get_uses_in(self, scope: Scope) -> list[NameUse]:
        return [ use for use in self.uses if self.get_scope(use) is scope ]

    def _find_scopes(self):
        for use in self.uses:
            if not use.is_bound and not use.is_naming or use.is_member(): continue

            scopes = self._get_scopes(use)
            if scopes and not self._has_scope(scopes[0]) and not self._is_global(scopes[0]):
                self._scopes.append(scopes[0])

    def _has_scope(self, scope: Scope) -> bool:
        return any( scope is known for known in self._scopes )

    def _is_global(self, scope: Scope) -> bool:
        return any( use.is_global and scope.start <= use.line <= scope.end for use in self.uses )

    def _get_scopes(self, use: NameUse) -> list[Scope]:
        scopes = self._file.get_scopes_at(use.line)
        # Note: The name of a function belongs to what's around it.
        if use.is_naming: scopes = [ scope for scope in scopes if scope.start < use.line ]

        # Note: What a class has isn't its function's, if it's in one.
        owner = self._file.get_class_at(use.line)
        if use.is_naming and owner:
            scopes = [ scope for scope in scopes if scope.start >= owner.start ]

        return scopes
