# Python imports
import os
import re

# Lib imports

# Application imports
from ..dto import ClassInfo, FileSymbols, NameUse, Scope, Symbol, CLASS, FUNCTION, VARIABLE
from .reader import Reader



ANNOTATIONS: str       = r"(?:@\w+(?:\([^)]*\))?\s+)*"
CLASS_NAME: re.Pattern = re.compile(r"class_name\s+(\w+)")
EXTENDS: re.Pattern    = re.compile(r"(?:class_name\s+\w+\s+)?extends\s+(?:\"([^\"]+)\"|([\w.]+))")
INNER: re.Pattern      = re.compile(r"class\s+(\w+)(?:\s+extends\s+([\w.]+))?\s*:")
ENUM: re.Pattern       = re.compile(r"enum\s*(\w*)\s*\{([^}]*)\}?")
SIGNAL: re.Pattern     = re.compile(r"signal\s+(\w+)\s*(\([^)]*\))?")
FUNCTIONS: re.Pattern  = re.compile(
    ANNOTATIONS + r"(?:static\s+)?func\s+(\w+)\s*(\(.*?\))\s*(?:->\s*([\w.]+))?\s*:", re.DOTALL
)
VARIABLES: re.Pattern  = re.compile(
    ANNOTATIONS + r"(?:static\s+)?(?:var|const)\s+(\w+)\s*(?::\s*([\w.]+))?\s*(?::?=\s*(.*))?"
)
PARAMETER: re.Pattern  = re.compile(r"(\w+)\s*:\s*([\w.]+)")
NEW: re.Pattern        = re.compile(r"([\w.]+)\.new\(")
LOOP: re.Pattern       = re.compile(r"for\s+(\w+)\s*(?::\s*([\w.]+))?\s+in\b")
# Note: Longer ones are first, as they start the same.
NO_CODE: re.Pattern    = re.compile(
    r'"""(?:\\.|[^\\])*?"""'
    r"|'''(?:\\.|[^\\])*?'''"
    r'|"(?:\\.|[^"\\\n])*"'
    r"|'(?:\\.|[^'\\\n])*'"
    r"|#[^\n]*",
    re.DOTALL
)
BOUND: re.Pattern      = re.compile(
    r"\b(?:var|const|for)\s+$|\bfunc\s*\w*\s*\((?:(?:[^()]|\([^()]*\))*,)?\s*$"
)
NAMING: re.Pattern     = re.compile(r"\b(?:func|class|class_name|signal|enum)\s+$")
# Note: How many lines the parameters of a function, or the names of an enum, can take.
MAX_LINES: int         = 40
# Note: In letters, for the parameters in front of another.
MAX_SIGNATURE: int     = 1000



class GDScriptReader(Reader):
    """
        Goes by lines and indentation, as tree_sitter doesn't come with GDScript.
        Each file is a class of its own, and may have others in it.
    """

    extension: str                = ".gd"
    naming_words: tuple[str, ...] = (
        "func", "class", "class_name", "signal", "enum", "var", "const"
    )
    keywords: frozenset[str]      = frozenset(
        "and as assert await break breakpoint class class_name const continue elif else enum "
        "extends false for func if in is match not null or pass preload return self signal "
        "static super true var void when while".split()
    )
    self_names: tuple[str, ...]   = ("self",)
    super_names: tuple[str, ...]  = ("super",)
    has_implicit_self: bool       = True

    def __init__(self):
        super(GDScriptReader, self).__init__()

        self._file: FileSymbols = None
        self._lines: list[str]  = []
        # Note: The classes and functions that a line is in, with their indentation.
        self._owners: list[tuple[int, ClassInfo]] = []
        self._scopes: list[tuple[int, Scope]]     = []
        # Note: Where it goes on after something that takes more than one line.
        self._next: int                           = 0


    def read(self, path: str, text: str) -> FileSymbols:
        self._lines = text.split("\n")
        self._file  = FileSymbols(path)
        last        = len(self._lines) - 1
        # Note: Without a name, others can only use it by its path.
        main        = ClassInfo( name = os.path.basename(path), end = last, path = path )

        self._file.classes.append(main)
        self._owners = [ (-1, main) ]
        self._scopes = []
        self._next   = 0

        for number, line in enumerate(self._lines):
            code = line.strip()
            if not code or code.startswith("#") or number < self._next: continue

            for items in [self._owners, self._scopes]:
                while items and items[-1][0] >= self._get_indent(line):
                    items.pop()[1].end = number - 1

            self._read_line(number, code)

        for _, item in self._owners + self._scopes: item.end = last

        return self._file

    def find_names(self, text: str, name: str) -> list[NameUse]:
        code  = NO_CODE.sub(
            lambda found: re.sub(r"[^\n]", " ", found[0]), text
        )
        uses  = []
        for found in re.finditer(rf"\b{re.escape(name)}\b", code):
            start  = code.rfind("\n", 0, found.start()) + 1
            # Note: Parameters can be on lines of their own.
            around = code[max( 0, found.start() - MAX_SIGNATURE ):found.start()]
            uses.append( NameUse(
                name      = name,
                line      = code.count("\n", 0, start),
                column    = found.start() - start,
                before    = code[start:found.start()],
                is_bound  = bool( BOUND.search(around) ),
                is_naming = bool( NAMING.search(around) )
            ) )

        return uses

    def _get_indent(self, line: str) -> int:
        return len(line) - len( line.lstrip() )

    def _read_line(self, number: int, code: str):
        owner = self._owners[-1][1]
        scope = self._scopes[-1][1] if self._scopes else None

        if found := VARIABLES.match(code):
            name, kind, value = found.groups()
            kind              = kind or self._get_value_type(value or "")
            if scope:
                scope.types[name] = kind
            else:
                owner.add( Symbol(name, VARIABLE, name, kind, *self._locate(number, name)) )

            return

        if scope:
            loop = LOOP.match(code)
            if loop: scope.types[ loop[1] ] = loop[2] or ""
            return

        if found := CLASS_NAME.match(code):
            owner.name               = found[1]
            owner.line, owner.column = self._locate( number, found[1] )
            self._file.add(
                Symbol(found[1], CLASS, found[1], found[1], owner.line, owner.column)
            )

        if found := EXTENDS.match(code):
            owner.bases = [ os.path.basename(found[1]) if found[1] else found[2] ]
        elif found := INNER.match(code):
            info = ClassInfo(
                name  = found[1],
                bases = [ found[2] ] if found[2] else [],
                start = number,
                path  = self._file.path
            )
            info.line, info.column = self._locate( number, found[1] )
            self._file.classes.append(info)
            owner.add( Symbol(found[1], CLASS, found[1], found[1], info.line, info.column) )
            self._owners.append( (self._get_indent( self._lines[number] ), info) )
        elif found := SIGNAL.match(code):
            owner.add( Symbol(
                found[1], VARIABLE, self._get_label( found[1], found[2] or "" ), "Signal",
                *self._locate( number, found[1] )
            ) )
        elif code.startswith("enum"):
            self._read_enum(number, owner)
        elif "func" in code:
            self._read_function(number, owner)

    def _read_enum(self, number: int, owner: ClassInfo):
        found = ENUM.match( self._join(number, "}") )
        if not found: return

        if found[1]:
            owner.add(
                Symbol(found[1], VARIABLE, found[1], "", *self._locate( number, found[1] ))
            )
            return

        for name in re.findall(r"(?:^|,)\s*(\w+)", found[2]):
            owner.add( Symbol(name, VARIABLE, name, "", *self._locate(number, name)) )

    def _read_function(self, number: int, owner: ClassInfo):
        found = FUNCTIONS.match( self._join(number, ":") )
        if not found:
            self._next = number + 1
            return

        name, parameters, kind = found.groups()
        owner.add( Symbol(
            name, FUNCTION, self._get_label(name, parameters), kind or "",
            *self._locate(number, name)
        ) )

        scope = Scope( number, number, dict( PARAMETER.findall(parameters) ) )
        self._file.scopes.append(scope)
        self._scopes.append( (self._get_indent( self._lines[number] ), scope) )

    def _locate(self, number: int, name: str) -> tuple[int, int]:
        """ Where a name is, from this line on. """
        for offset, line in enumerate( self._lines[number:number + MAX_LINES] ):
            found = re.search( rf"\b{name}\b", line.partition("#")[0] )
            if found: return number + offset, found.start()

        return number, 0

    def _join(self, number: int, end: str) -> str:
        """ With those that follow, until one ends with it. """
        parts      = []
        self._next = number
        for line in self._lines[number:number + MAX_LINES]:
            self._next += 1
            code = line.partition("#")[0].strip()
            parts.append(code)
            if code.endswith(end): break
            # Note: Functions can have their code right after the colon.
            if end == ":" and FUNCTIONS.match( " ".join(parts) ): break

        return " ".join(parts)

    def _get_value_type(self, value: str) -> str:
        found = NEW.match(value)
        return found[1] if found else ""
