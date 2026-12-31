# Python imports

# Lib imports

# Application imports
from ..dto import ModeRequest
from .registry import Registry



class Help:
    """ Lists the commands. """

    def __init__(self, registry: Registry):
        super(Help, self).__init__()

        self._registry: Registry = registry


    def run(self, request: ModeRequest):
        commands = self._registry.get_all()
        width    = max( len(command.name) for command in commands )

        for command in commands:
            request.show(f":{command.name:<{width}}  {command.help}")

        request.show(f":{'12':<{width}}  Goes to a line")
        request.show(
            "Lines go before a command: % for the file, 5,20 for lines, '<,'> for the selection"
        )
