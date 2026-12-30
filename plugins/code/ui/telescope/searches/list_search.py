# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..utils.fuzzy_filter import FuzzyFilter
from ..widgets.result_list import ResultList
from ..widgets.search_entry import SearchEntry
from .base_search import BaseSearch, MAX_ROWS



REFRESH_DELAY: int = 150



class ListSearch(BaseSearch):
    """ Lists everything once, and filters that by the query. """

    limit: int = 100000

    def __init__(self, result_list: ResultList, search_entry: SearchEntry):
        super(ListSearch, self).__init__(result_list, search_entry)

        self._filter: FuzzyFilter = FuzzyFilter()
        self._timeout_id: int     = None


    def stop(self):
        self._clear_timeout()
        super(ListSearch, self).stop()

    def clear(self):
        super(ListSearch, self).clear()
        self._filter.clear()

    def on_query_changed(self):
        # Note: What matches best changed, so start from the top.
        self._refresh(is_kept = False)

    def _on_items(self, items: list[dict]):
        self._filter.add(items)

        # Note: Filters everything again, so not on each of a lot of batches.
        if self._timeout_id: return
        self._timeout_id = GLib.timeout_add(REFRESH_DELAY, self._on_refresh_timeout)

    def _on_refresh_timeout(self) -> bool:
        self._timeout_id = None
        self._refresh()

        return False

    def _show_results(self):
        self._clear_timeout()
        self._refresh()

    def _refresh(self, is_kept: bool = True):
        query        = self.search_entry.get_query()
        items, count = self._filter.find(query, MAX_ROWS)
        selected     = self.result_list.get_selected() if is_kept else None

        if not selected and not query:
            selected = next( (item for item in items if item.get("selected")), None )

        self.result_list.set_marked(query)
        self.result_list.show_items(items, selected)
        self._show_count(count)

    def _clear_timeout(self):
        if not self._timeout_id: return

        GLib.source_remove(self._timeout_id)
        self._timeout_id = None
