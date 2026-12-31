# Python imports
from dataclasses import asdict

# Lib imports

# Application imports
from ..dto import ExceptionFilter



class ExceptionFilters:
    """ Which exceptions to stop at. Servers only tell what they have once they run. """

    def __init__(self):
        super(ExceptionFilters, self).__init__()

        self._filters: dict[str, list[ExceptionFilter]] = {}


    def load(self, data: dict):
        for adapter, filters in data.items():
            self._filters[adapter] = [ ExceptionFilter(**item) for item in filters ]

    def to_dict(self) -> dict:
        return {
            adapter: [ asdict(item) for item in filters ]
            for adapter, filters in self._filters.items()
        }

    def update(self, adapter: str, filters: list[ExceptionFilter]):
        self._filters[adapter] = filters

    def get(self, adapter: str) -> list[ExceptionFilter]:
        return self._filters.get(adapter, [])

    def get_enabled(self, adapter: str) -> dict[str, bool]:
        return { item.id: item.is_enabled for item in self.get(adapter) }
