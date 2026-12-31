# Python imports

# Lib imports

# Application imports
from ..dto import ModeRequest
from ..utils.buffer_edits import move_to_line



class GoTo:
    """ Goes to a line. It has no name, as it's only a number. """

    def run(self, request: ModeRequest):
        if not request.lines: return

        move_to_line( request.view, request.lines[1] )
