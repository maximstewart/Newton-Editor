# Python imports

# Lib imports

# Application imports
from .base_search import BaseSearch



MIN_QUERY: int = 2



class LiveSearch(BaseSearch):
    """ Searches again on every change of the query. """

    def on_query_changed(self):
        self.start(self._mode, self._root)

    def _run(self):
        # Note: The fuzzy filter doesn't find what a live search matched on.
        self.result_list.set_marked("")

        if len( self.search_entry.get_query() ) < MIN_QUERY:
            self.search_entry.show_status(f"Type {MIN_QUERY} or more letters")
            return

        super(LiveSearch, self)._run()

    def _on_items(self, items: list[dict]):
        self.result_list.add_items(items)

    def _show_results(self):
        self._show_count( len(self.result_list.store) )
