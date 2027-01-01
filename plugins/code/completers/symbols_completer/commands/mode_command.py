# Python imports

# Lib imports

# Application imports
from .place_command import PlaceCommand



class ModeCommand:
    """ Lets a command be typed in command mode. """

    def __init__(self, name: str, help: str, command: PlaceCommand):
        super(ModeCommand, self).__init__()

        self.name: str              = name
        self.help: str              = help
        self._command: PlaceCommand = command


    def run(self, request):
        reason = self._command.get_obstacle(request.view)
        if reason:
            request.fail(reason)
            return

        # Note: The user ends up elsewhere, to go on editing there.
        request.leave()
        self._command.execute(request.view)
