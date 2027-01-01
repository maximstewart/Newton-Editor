# Python imports
import os
import re

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import Gio
from gi.repository import GtkSource

# Application imports



UNKNOWN_TYPE: str         = "octet-stream"
# Note: Options of 'env' that have their value in the next word.
ENV_OPTIONS: list[str]    = ["-u", "-C", "--unset", "--chdir"]
VERSION: re.Pattern       = re.compile(r"[\d.]+$")
EXTENSION: re.Pattern     = re.compile(r"\*(\.\w+)")
# Note: GtkSource's languages, and the programs that run scripts in them.
PROGRAMS: dict[str, str]  = {
    "awk":        "awk gawk mawk nawk",
    "commonlisp": "clisp sbcl",
    "dart":       "dart",
    "erlang":     "escript",
    "fish":       "fish",
    "gdscript":   "godot",
    "groovy":     "groovy",
    "haskell":    "runghc runhaskell stack",
    "js":         "bun deno node nodejs qjs",
    "julia":      "julia",
    "kotlin":     "kotlin",
    "lua":        "lua luajit",
    "makefile":   "gmake make",
    "ocaml":      "ocaml",
    "octave":     "octave",
    "perl":       "perl",
    "php":        "php",
    "powershell": "pwsh",
    "python":     "ipython pypy python uv",
    "r":          "Rscript",
    "ruby":       "jruby ruby",
    "scala":      "scala",
    "scheme":     "guile racket",
    "sh":         "ash bash busybox dash ksh mksh sh zsh",
    "swift":      "swift",
    "tcl":        "expect tclsh wish",
    "typescript": "ts-node tsx"
}
LANGUAGES: dict[str, str] = {
    program: language for language, programs in PROGRAMS.items() for program in programs.split()
}



class FileTypes:
    """
        Finds out which of GtkSource's languages a file is in. Plugins go by a name that
        comes from its content type instead, such as 'shellscript' for 'sh'.
    """

    def __init__(self):
        super(FileTypes, self).__init__()

        self._manager: GtkSource.LanguageManager = GtkSource.LanguageManager.get_default()


    def get_all(self) -> list[tuple[str, str]]:
        """ The id and name of each, without those that are only parts of others. """
        languages = [ self.get_language(name) for name in self._manager.get_language_ids() ]
        return sorted(
            (language.get_id(), language.get_name())
            for language in languages if not language.get_hidden()
        )

    def get_language(self, language_id: str) -> GtkSource.Language:
        """ Returns None if there is no such language. """
        return self._manager.get_language(language_id) if language_id else None

    def find(self, text: str) -> str:
        """ Takes an id, a name, or a program, such as 'bash'. Returns an empty text if unknown. """
        text  = text.lower()
        names = { name.lower(): language_id for language_id, name in self.get_all() }

        for language_id, _ in self.get_all():
            if language_id.lower() == text: return language_id

        return names.get(text) or LANGUAGES.get(text, "")

    def find_by_name(self, fname: str) -> str:
        return self._get_id( self._manager.guess_language(fname, None) )

    def find_by_content_type(self, content_type: str) -> str:
        return self._get_id( self._manager.guess_language(None, content_type) )

    def find_by_shebang(self, line: str) -> str:
        """ Gets the first line, and returns an empty text if it doesn't tell. """
        if not line.startswith("#!"): return ""

        program = self._get_program( line[2:].split() )
        return LANGUAGES.get(program) or LANGUAGES.get( VERSION.sub("", program), "" )

    def is_known_name(self, fname: str) -> bool:
        """ If there is no need to look at what's in the file. """
        return bool( self.find_by_name(fname) ) or not self.get_ftype_by_name(fname) == UNKNOWN_TYPE

    def get_ftype(self, language_id: str) -> str:
        """ What files of the language get as their type if they have its extension. """
        language = self.get_language(language_id)
        types    = [ self.to_ftype(name) for name in language.get_mime_types() ]
        found    = EXTENSION.match( (language.get_globs() or [""])[0] )
        ftype    = self.get_ftype_by_name(f"a{found[1]}") if found else UNKNOWN_TYPE

        # Note: Others can have the same extension, such as Qt's translations with '.ts'.
        if ftype in types: return ftype
        if types:          return types[0]

        return language_id if ftype == UNKNOWN_TYPE else ftype

    def get_ftype_by_name(self, fname: str) -> str:
        content_type, is_uncertain = Gio.content_type_guess(fname, None)
        return self.to_ftype(content_type)

    def to_ftype(self, content_type: str) -> str:
        return ( Gio.content_type_get_mime_type(content_type) or content_type ) \
                    .replace("application/", "") \
                    .replace("text/", "") \
                    .replace("x-", "")

    def _get_id(self, language: GtkSource.Language) -> str:
        return language.get_id() if language else ""

    def _get_program(self, words: list[str]) -> str:
        """ Looks through 'env', such as in '/usr/bin/env -S LANG=C python3 -u'. """
        if not words: return ""

        program = os.path.basename(words[0])
        if not program == "env": return program

        words = words[1:]
        while words:
            word = words.pop(0)
            if word in ENV_OPTIONS:
                words = words[1:]
                continue

            # Note: What to run can be right behind it.
            for option in ["--split-string=", "-S"]: word = word.removeprefix(option)
            if word and not word.startswith("-") and not "=" in word: return os.path.basename(word)

        return ""
