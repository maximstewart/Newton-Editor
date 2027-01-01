# Python imports
import os
import re

# Lib imports

# Application imports



UNSAFE            = re.compile(r"([^\w@%+=:,./-])")
# Note: The only ones that a '\' does something for in double quotes.
IN_DOUBLE: str    = "\"\\$`"
# Note: A command, or a file, comes after these.
SEPARATORS: str   = "|&;("
REDIRECTIONS: str = "<>"



class ShellWord:
    """
        The last word of a shell command, as a path that's being typed.
        before:     What's in front of the name that's typed.
        name:       The start of that name, without quotes and '\\'.
        is_program: If it's the first word, and has no '/'.
    """

    def __init__(self, command: str):
        super(ShellWord, self).__init__()

        self._path: str       = ""
        self._quote: str      = ""
        # Note: Where the word, its last name, and the open quote start.
        self._start: int      = 0
        self._name_start: int = 0
        self._quote_at: int   = 0
        self._is_first: bool  = True

        self._parse(command)

        folder, self.name     = os.path.split(self._path)
        self.before: str      = command[:self._name_start]
        self.is_program: bool = self._is_first and not "/" in self._path

        self._folder: str     = self._path[:len(self._path) - len(self.name)]
        self._has_home: bool  = command[self._start:self._start + 1] == "~"


    def get_folder(self) -> str:
        # Note: Shells take a '~' in quotes as it is.
        return os.path.expanduser(self._folder) if self._has_home else self._folder

    def write(self, name: str) -> str:
        """ The name as it has to be in the command. """
        if not self._quote: return UNSAFE.sub(r"\\\1", name)

        if self._quote == "'":
            text = name.replace("'", "'\\''")
        else:
            text = "".join( f"\\{char}" if char in IN_DOUBLE else char for char in name )

        opening = self._quote if self._quote_at >= self._name_start else ""
        # Note: More comes after a folder.
        return f"{opening}{text}{'' if name.endswith('/') else self._quote}"

    def _parse(self, command: str):
        is_escaped = False

        for i, char in enumerate(command):
            if is_escaped:
                is_escaped = False
                if self._quote and not char in IN_DOUBLE: self._path += "\\"
                self._add(char, i)
            elif char == "\\" and not self._quote == "'":
                is_escaped = True
            elif self._quote:
                if char == self._quote:
                    self._quote = ""
                else:
                    self._add(char, i)
            elif char in "'\"":
                self._quote    = char
                self._quote_at = i
            elif char.isspace():
                # Note: There can be several, or some before the first word.
                if i > self._start: self._is_first = False
                self._begin(i + 1)
            elif char in SEPARATORS:
                self._begin(i + 1)
                self._is_first = True
            elif char in REDIRECTIONS:
                self._begin(i + 1)
                self._is_first = False
            else:
                self._add(char, i)

    def _begin(self, start: int):
        self._path       = ""
        self._start      = start
        self._name_start = start

    def _add(self, char: str, i: int):
        self._path += char
        if char == "/": self._name_start = i + 1
