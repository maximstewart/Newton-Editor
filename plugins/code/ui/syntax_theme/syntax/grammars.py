# Python imports
from dataclasses import dataclass
from pathlib import Path

# Lib imports

# Application imports



QUERIES_PATH: Path        = Path(__file__).resolve().parent.parent / "queries"
# Note: Grammars that go on with the queries of another.
INHERITS: dict[str, str]  = { "cpp": "c" }
# Note: What GtkSource calls languages, and how code blocks in Markdown name them.
NAMES: dict[str, str]     = {
    "bash":       "sh shell zsh console",
    "c":          "chdr h",
    "cpp":        "cpphdr c++ cc hpp cxx",
    "go":         "golang",
    "javascript": "js jsx node mjs",
    "json":       "jsonc",
    "markdown":   "md",
    "python":     "python3 py",
    "xml":        "svg xslt docbook mallard",
    "yaml":       "yml"
}
GRAMMARS: dict[str, str]  = {
    name: grammar for grammar, names in NAMES.items() for name in names.split()
}



@dataclass
class Grammar:
    """
        name:       What tree_sitter calls it.
        styles:     Finds what gets which style.
        injections: Finds code in other languages. It's None if there can't be any.
    """
    name: str         = ""
    parser: any       = None
    styles: any       = None
    injections: any   = None



class Grammars:
    """ Loads what's needed for a language as it's used first. """

    def __init__(self):
        super(Grammars, self).__init__()

        self._grammars: dict[str, Grammar] = {}


    def find(self, name: str) -> Grammar:
        """ Returns None if we don't have any for it. """
        name = name.lower()
        name = GRAMMARS.get(name, name)
        if name in self._grammars: return self._grammars[name]

        # Note: The name can come from a file, so it can be anything.
        if not name.isidentifier():           return None
        if not (QUERIES_PATH / name).is_dir(): return None

        # Note: The plugin could be loaded after us, so it's looked for again next time.
        try:
            from tree_sitter.tree_sitter import load_language
        except ImportError:
            logger.debug("Syntax Theme: The tree_sitter plugin isn't loaded")
            return None

        self._grammars[name] = self._load( name, load_language(name) )
        return self._grammars[name]

    def _load(self, name: str, language) -> Grammar:
        # Note: It's been logged already. Happens with an older 'languages.so'.
        if not language: return None

        from tree_sitter.libs.tree_sitter import Parser, Query, QueryError

        try:
            injections = self._read(name, "injections")
            return Grammar(
                name       = name,
                parser     = Parser(language),
                styles     = Query( language, self._read(name, "highlights") ),
                injections = Query(language, injections) if injections else None
            )
        except (OSError, QueryError) as e:
            logger.warning(f"Syntax Theme: Couldn't load the queries of '{name}': {repr(e)}")

        return None

    def _read(self, name: str, kind: str) -> str:
        names = [ INHERITS[name], name ] if name in INHERITS else [name]
        paths = [ QUERIES_PATH / name / f"{kind}.scm" for name in names ]

        return "\n".join( path.read_text() for path in paths if path.is_file() )
