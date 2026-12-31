# Python imports
import re
from pathlib import Path

# Lib imports

# Application imports



# Note: Of the LSP.
PACKAGE: int           = 4
CLASS: int             = 5
METHOD: int            = 6

# Note: Such as '@Test' and '@ParameterizedTest'.
ANNOTATION: re.Pattern = re.compile(r"@[\w.]*Test\w*")



class TestFinder:
    """ Works out which JUnit tests of a file to run, from the symbols in it. """

    def __init__(self, path: str, symbols: list[dict]):
        super(TestFinder, self).__init__()

        self._name: str           = Path(path).stem
        self._lines: list[str]    = Path(path).read_text(errors = "replace").splitlines()
        # Note: Without a range, there's no telling what is where.
        self._symbols: list[dict] = [ symbol for symbol in symbols if "range" in symbol ]


    def find(self, line: int) -> tuple[list[dict], str]:
        """
            Returns the classes that lead to the tests, with the innermost one last,
            and the method if it's about a single one. Without a line, it's about
            all of the file.
        """
        classes = self._get_kind(self._symbols, CLASS)
        found   = []
        while inside := self._get_at(classes, line):
            found.append(inside)
            classes = self._get_kind(inside.get("children") or [], CLASS)

        if not found: return self._get_main_class(), ""

        methods = self._get_kind(found[-1].get("children") or [], METHOD)
        method  = self._get_at(methods, line)

        return found, self._get_name(method) if method and self._is_test(method) else ""

    def get_class_name(self, classes: list[dict]) -> str:
        """ Returns it the way that Java names it. """
        packages = self._get_kind(self._symbols, PACKAGE)
        name     = "$".join( map(self._get_name, classes) )

        return f"{packages[0]['name']}.{name}" if packages else name

    def _get_main_class(self) -> list[dict]:
        classes = self._get_kind(self._symbols, CLASS)
        # Note: A file can have more than one, but only one of its name.
        classes.sort( key = lambda symbol: not self._get_name(symbol) == self._name )

        return classes[:1]

    def _get_kind(self, symbols: list[dict], kind: int) -> list[dict]:
        return [ symbol for symbol in symbols if symbol["kind"] == kind ]

    def _get_at(self, symbols: list[dict], line: int) -> dict:
        if line is None: return None

        return next(
            (
                symbol for symbol in symbols
                if symbol["range"]["start"]["line"] <= line <= symbol["range"]["end"]["line"]
            ),
            None
        )

    def _get_name(self, symbol: dict) -> str:
        # Note: Methods come with their parameters, and generic classes with their types.
        return re.split( r"[(<]", symbol["name"] )[0].strip()

    def _is_test(self, method: dict) -> bool:
        """ In JUnit 3, it's the name that makes it one. """
        start = method["range"]["start"]["line"]
        end   = method["selectionRange"]["start"]["line"]
        text  = "\n".join( self._lines[start:end + 1] )

        return bool( ANNOTATION.search(text) ) or method["name"].startswith("test")
