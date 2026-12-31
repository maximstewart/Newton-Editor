# Python imports

# Lib imports

# Application imports
from ..dto import CommandEntry



class Registry:
    """ The commands there are, by name. """

    def __init__(self):
        super(Registry, self).__init__()

        self._commands: dict[str, CommandEntry] = {}


    def add(self, command: CommandEntry):
        self._commands[command.name] = command

    def remove(self, name: str):
        self._commands.pop(name, None)

    def get(self, name: str) -> CommandEntry:
        return self._commands.get(name)

    def get_all(self) -> list[CommandEntry]:
        return list( self._commands.values() )
