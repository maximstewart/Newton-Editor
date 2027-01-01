# Python imports
import os
import re

# Lib imports

# Application imports
from ..dto import Completion, CompletionRow
from ..utils import PathCompleter, ShellWord
from .command_line import LINES
from .registry import Registry



LINE = re.compile(rf"(?P<lines>[\s:]*{LINES}\s*)(?P<name>[A-Za-z]+|!)(?P<args>.*)", re.DOTALL)
PATH = re.compile(r"(?P<space>\s+)(?P<path>.*)", re.DOTALL)



class LineCompleter:
    """ Finds the commands, or what can go after them, that fit to what's typed. """

    def __init__(self, registry: Registry, get_root: callable):
        super(LineCompleter, self).__init__()

        self._registry: Registry   = registry
        self._get_root: callable   = get_root
        self._paths: PathCompleter = PathCompleter()


    def complete(self, text: str) -> Completion:
        """ Returns None if nothing fits, or it's for something else. """
        match = LINE.fullmatch(text)
        if not match: return None

        before, name, args = match["lines"], match["name"], match["args"]
        if name == "!": return self._complete_shell(f"{before}!", args)
        if not args:    return self._complete_command(before, name)

        found = PATH.fullmatch(args)
        if not found: return None

        before = f"{before}{name}{found['space']}"
        if name == "e": return self._complete_path(before, found["path"])

        return self._complete_value(before, name, found["path"])

    def _complete_value(self, before: str, name: str, typed: str) -> Completion:
        """ For commands that know what can go after them. """
        command = self._registry.get(name)
        if not command or not hasattr(command.handler, "get_values"): return None

        typed  = typed.lower()
        values = [
            (value, detail) for value, detail in command.handler.get_values()
            if value.lower().startswith(typed) or detail.lower().startswith(typed)
        ]
        if not values: return None

        # Note: Sorting keeps the order of those that are the same in this.
        values.sort( key = lambda item: (
            not item[0].lower() == typed, not item[0].lower().startswith(typed)
        ) )

        return Completion(
            before = before,
            rows   = [ CompletionRow(value, value, detail) for value, detail in values ],
            count  = len(values)
        )

    def _complete_command(self, before: str, name: str) -> Completion:
        commands = [
            command for command in self._registry.get_all()
            if command.name.lower().startswith( name.lower() )
        ]
        if not commands: return None

        # Note: Sorting keeps the order of those that are the same in this.
        commands.sort( key = lambda command: (
            not command.name == name, not command.name.startswith(name)
        ) )

        return Completion(
            before = before,
            rows   = [
                CompletionRow(command.name, command.name, command.help) for command in commands
            ],
            count  = len(commands)
        )

    def _complete_path(self, before: str, path: str) -> Completion:
        name  = os.path.basename(path)
        typed = path[:len(path) - len(name)]

        return self._list(
            f"{before}{typed}", (os.path.expanduser(typed), name), lambda name: name
        )

    def _complete_shell(self, before: str, command: str) -> Completion:
        word = ShellWord(command)
        if word.is_program: return None

        return self._list(
            f"{before}{word.before}", (word.get_folder(), word.name), word.write
        )

    def _list(self, before: str, place: tuple[str, str], write: callable) -> Completion:
        """ The place is a folder, and the start of a name in it. """
        folder, start = place
        root          = self._get_root()
        if not os.path.isabs(folder) and not root: return None

        folder        = os.path.normpath( os.path.join(root, folder) )
        names, count  = self._paths.get_names(folder, start)
        if not names: return None

        home          = os.path.expanduser("~")
        is_in_home    = folder == home or folder.startswith(f"{home}/")
        return Completion(
            before = before,
            title  = f"~{folder[len(home):]}" if is_in_home else folder,
            rows   = [
                CompletionRow(
                    text      = write(name),
                    label     = name,
                    is_folder = name.endswith("/")
                ) for name in names
            ],
            count  = count
        )
