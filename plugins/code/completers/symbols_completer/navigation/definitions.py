# Python imports

# Lib imports

# Application imports
from ..dto import NameUse, Target, MEMBER, TYPE, UNKNOWN
from .name_resolver import NameResolver



class Definitions:
    """ Where something is defined, and what's made from it. """

    def find(self, resolver: NameResolver, use: NameUse) -> list[Target]:
        """ There can be more than one if it's not clear what it is. """
        target = resolver.find(use)
        if target.path:                return [target]
        if not target.kind == UNKNOWN: return []
        if not target.is_member:       return resolver.find_globals(use.name)

        # Note: Classes can use what only those have that are based on them.
        found = resolver.find_members(use.name, target.info) if target.info else []
        return found or resolver.find_members(use.name)

    def find_implementations(self, resolver: NameResolver, use: NameUse) -> list[Target]:
        found = []
        for target in self.find(resolver, use):
            if target.kind == MEMBER:
                found += resolver.find_members(target.name, target.info)
            elif target.kind == TYPE:
                found += [ resolver.to_type(info) for info in resolver.find_subclasses(target.info) ]

        return self._get_unique(found)

    def _get_unique(self, targets: list[Target]) -> list[Target]:
        return list( { (item.path, item.line, item.column): item for item in targets }.values() )
