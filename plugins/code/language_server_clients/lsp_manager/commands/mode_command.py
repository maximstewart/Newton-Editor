# Python imports

# Lib imports

# Application imports
from .position_request import PositionRequest



class ModeCommand:
    """ Lets a request be typed in command mode. """

    def __init__(self, name: str, help: str, command: PositionRequest):
        super(ModeCommand, self).__init__()

        self.name: str                 = name
        self.help: str                 = help
        self._command: PositionRequest = command


    def run(self, request):
        file    = request.view.command.get_file(request.view)
        session = self._command.lsp_manager.sessions.get(file.ftype) if file else None

        if not session or not session.is_ready():
            request.fail(f"No language client is ready for: {file.ftype if file else 'this'}")
            return

        # Note: The user ends up elsewhere, to go on editing there.
        request.leave()
        self._command.execute(request.view)
