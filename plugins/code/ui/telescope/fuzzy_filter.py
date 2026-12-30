# Python imports
import heapq
import os
import re

# Lib imports

# Application imports



class FuzzyFilter:
    """ Finds items that have the letters of a query in the same order. """

    def __init__(self):
        super(FuzzyFilter, self).__init__()

        self._items: list[tuple] = []


    def __len__(self) -> int:
        return len(self._items)

    def clear(self):
        self._items = []

    def add(self, items: list[dict]):
        self._items += [ (item.get("filter", item["label"]).lower(), item) for item in items ]

    def find(self, query: str, limit: int) -> tuple[list[dict], int]:
        """ Returns the best items, and how many there are in total. """
        if not query.strip():
            return [ item for _, item in self._items[:limit] ], len(self._items)

        query  = query.strip().lower()
        regex  = self._to_regex(query)
        ranked = []

        for index, (label, item) in enumerate(self._items):
            match = regex.search(label)
            if not match: continue

            rank = self._get_rank(query, label, match)
            ranked.append( (rank, len(label), index, item) )

        best = heapq.nsmallest(limit, ranked)
        return [ item for *_, item in best ], len(ranked)

    @staticmethod
    def get_positions(query: str, label: str) -> list[int]:
        """ Which letters of the label to mark. """
        query = query.strip().lower()
        label = label.lower()
        start = label.rfind(query)
        if start > -1: return list( range(start, start + len(query)) )

        positions = []
        index     = -1
        for char in query.replace(" ", ""):
            index = label.find(char, index + 1)
            if index == -1: return []
            positions.append(index)

        return positions

    def _to_regex(self, query: str) -> re.Pattern:
        first, *rest = [ re.escape(char) for char in query.replace(" ", "") ]
        # Note: '.*?' would be slow on long labels that don't match.
        return re.compile(
            first + "".join( f"(?:(?!{char}).)*{char}" for char in rest ), re.DOTALL
        )

    def _get_rank(self, query: str, label: str, match: re.Match) -> int:
        """ Lower is better. File names go before folders, and whole before spread. """
        if query in os.path.basename(label): return 0
        if query in label:                   return 1

        return 2 + match.end() - match.start()
