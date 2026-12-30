# Python imports

# Lib imports

# Application imports
from ..dto.search_mode import SearchMode
from ..widgets.result_list import ResultList
from ..widgets.search_entry import SearchEntry
from .search_request import SearchRequest



MAX_ROWS: int = 1000



class BaseSearch:
    """ Runs the search of a mode, and shows how it's going. """

    limit: int = MAX_ROWS

    def __init__(self, result_list: ResultList, search_entry: SearchEntry):
        super(BaseSearch, self).__init__()

        self.result_list: ResultList   = result_list
        self.search_entry: SearchEntry = search_entry

        self._mode: SearchMode         = None
        self._root: str                = ""
        self._request: SearchRequest   = None
        self._is_searching: bool       = False


    def start(self, mode: SearchMode, root: str):
        self.clear()

        self._mode = mode
        self._root = root

        self._run()

    def stop(self):
        self._is_searching = False
        if not self._request: return

        self._request.cancel()
        self._request = None
        self._mode.handler.stop()

    def clear(self):
        self.stop()
        self.result_list.clear()

    def on_query_changed(self):
        raise NotImplementedError

    def _on_items(self, items: list[dict]):
        raise NotImplementedError

    def _show_results(self):
        raise NotImplementedError

    def _run(self):
        self._request = SearchRequest(self.search_entry.get_query(), self._root, self.limit)
        self._request.set_callbacks(self._on_items, self._on_finish)

        self._is_searching = True
        self.search_entry.show_status("Searching...")
        self._mode.handler.search(self._request)

    def _on_finish(self, message: str):
        self._is_searching = False
        self._show_results()

        if message: self.search_entry.show_status(message)

    def _show_count(self, count: int):
        is_more = self._request and self._request.is_full

        text = "No results" if not count else f"{count}{'+' if is_more else ''} result{'' if count == 1 else 's'}"
        if count > MAX_ROWS:   text = f"{text}, showing {MAX_ROWS}"
        if self._is_searching: text = "Searching..."

        self.search_entry.show_status(text)
