# Python imports

# Lib imports

# Application imports
from ..dto import ModeRequest



class GoTo:
    """ Goes to a line. It has no name, as it's only a number. """

    def run(self, request: ModeRequest):
        if not request.lines: return

        buffer = request.view.get_buffer()
        itr    = buffer.get_iter_at_line( request.lines[1] )

        buffer.place_cursor(itr)
        request.view.scroll_to_iter(itr, 0.2, False, 0, 0)
