# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class RegisterSearchModeEvent(CodeEvent):
    """
        Adds a search to Telescope.

        binding: Optional. Key that opens Telescope in this search.
        is_live: True searches again on every change of the query. False lists
                 everything once, and Telescope filters it.
        handler: An object with:
            search(request): Starts a search. See 'SearchRequest' for what it has.
            stop():          Ends a running search.
            activate(item):  Optional. Returns True if it took care of the picked
                             item. Telescope opens it otherwise.

        Items are dicts with:
            label:    What to show.
            filter:   Optional. What to filter by, instead of the label.
            detail:   Optional. Shown beside the label.
            path:     Optional. File to preview and open.
            buffer:   Optional. Buffer of a loaded file, used instead of the path.
            line:     Optional. Where to go to, starting at 0.
            column:   Optional. Same.
            selected: Optional. True selects it at first.
            data:     Optional. Anything the handler needs itself.
    """
    name: str       = ""
    title: str      = ""
    binding: str    = ""
    is_live: bool   = False
    handler: object = None
