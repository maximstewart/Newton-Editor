# Python imports

# Lib imports

# Application imports
from ..dto import PlaceQuery
from ..navigation import Requests, DEFINITION, IMPLEMENTATIONS, REFERENCES



class PlaceCommand:
    """ Base for commands that look for what is under the cursor. """

    name: str                = ""
    binding: str | list[str] = ""
    kind: str                = ""

    def __init__(self, requests: Requests):
        super(PlaceCommand, self).__init__()

        self._requests: Requests = requests


    def execute(self, view: any, *args, **kwargs):
        logger.debug(f"Command: {self.name}")

        query = self._get_query(view)
        if query.file: self._requests.start(query)

    def get_obstacle(self, view) -> str:
        """ Why it can't be done, or an empty text. """
        return self._requests.get_obstacle( self._get_query(view) )

    def _get_query(self, view) -> PlaceQuery:
        file = view.command.get_file(view)
        if not file: return PlaceQuery(self.kind)

        itr = file.buffer.get_iter_at_mark( file.buffer.get_insert() )
        return PlaceQuery( self.kind, file, itr.get_line(), itr.get_line_offset() )



class Definition(PlaceCommand):
    name: str    = "goto_definition"
    binding: str = "<Control>g"
    kind: str    = DEFINITION



class References(PlaceCommand):
    name: str          = "find_references"
    # Note: Has no key, but is ':references' in command mode.
    binding: list[str] = []
    kind: str          = REFERENCES



class Implementation(PlaceCommand):
    name: str    = "find_implementations"
    binding: str = "<Shift><Control>i"
    kind: str    = IMPLEMENTATIONS
