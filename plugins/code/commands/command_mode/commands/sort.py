# Python imports
import re

# Lib imports

# Application imports
from ..dto import ModeRequest
from ..substitution import TextLines
from ..utils.buffer_edits import get_text
from .lines import change_lines, count_lines, get_range



FLAGS  = re.compile(r"(?P<reverse>!?)\s*(?P<flags>[niu\s]*)")
NUMBER = re.compile(r"-?\d+", re.ASCII)



class Sort:
    """ Sorts lines. """

    def run(self, request: ModeRequest):
        match = FLAGS.fullmatch(request.args)
        if not match:
            request.fail("It has to look like: sort, sort!, or sort n, with n, i, and u")
            return

        lines = TextLines( get_text(request.view.get_buffer()) )
        found = get_range(request, lines, is_all = True)
        if not found: return

        first, last = found
        texts       = lines.texts[first:last + 1]
        edits       = lines.get_replace( first, last, self._sort(texts, match) )

        if not edits:
            request.show("They are sorted already")
            return

        if change_lines(request, edits, first):
            request.show(f"Sorted {count_lines( len(texts) )}")

    def _sort(self, texts: list[str], match: re.Match) -> list[str]:
        flags  = match["flags"]
        to_key = self._to_number if "n" in flags else str.lower if "i" in flags else str
        result = sorted(texts, key = to_key)

        if match["reverse"]: result.reverse()
        if not "u" in flags: return result

        # Note: Not by number, as that would drop lines that aren't duplicates.
        to_same = str.lower if "i" in flags else str
        return [
            text for i, text in enumerate(result)
            if i == 0 or not to_same(text) == to_same(result[i - 1])
        ]

    def _to_number(self, text: str) -> tuple:
        """ Lines without a number come first. """
        number = NUMBER.search(text)
        return (1, int(number[0])) if number else (0, 0)
