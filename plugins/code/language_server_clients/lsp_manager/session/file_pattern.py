# Python imports
import os
import re
from urllib.parse import unquote, urlsplit

# Lib imports

# Application imports



# Note: Longer ones come first, as they'd be taken for shorter ones otherwise.
TOKENS: re.Pattern = re.compile(r"\*\*/|\*\*|\*|\?|\[[^\]]+\]|\{[^}]*\}|.", re.DOTALL)



class FilePattern:
    """ Which files a server wants to be told about, and what of them. """

    def __init__(self, watcher: dict, workspace_path: str):
        super(FilePattern, self).__init__()

        pattern = watcher["globPattern"]
        folder  = workspace_path
        if isinstance(pattern, dict):
            base    = pattern["baseUri"]
            uri     = base if isinstance(base, str) else base["uri"]
            folder  = unquote( urlsplit(uri).path )
            pattern = pattern["pattern"]

        # Note: A sum of 1 for created, 2 for changed, and 4 for deleted.
        self._kinds: int        = watcher.get("kind") or 7
        self._regex: re.Pattern = re.compile(
            self._get_start(folder, pattern) + self._to_regex(pattern), re.DOTALL
        )


    def matches(self, path: str, change_type: int) -> bool:
        """ The type is 1 for created, 2 for changed, and 3 for deleted. """
        if not self._kinds & (1 << change_type - 1): return False
        return bool( self._regex.fullmatch(path) )

    def _get_start(self, folder: str, pattern: str) -> str:
        """ Patterns are about what's in the folder, unless they have a full path. """
        return "" if os.path.isabs(pattern) else re.escape( os.path.join(folder, "") )

    def _to_regex(self, pattern: str) -> str:
        return "".join( map(self._to_part, TOKENS.findall(pattern)) )

    def _to_part(self, token: str) -> str:
        match token:
            case "**/": return "(?:.*/)?"
            case "**":  return ".*"
            case "*":   return "[^/]*"
            case "?":   return "[^/]"

        if len(token) == 1: return re.escape(token)

        inside = token[1:-1]
        if token[0] == "{":
            return f"(?:{'|'.join( map(self._to_regex, inside.split(',')) )})"

        is_negated = inside[0] == "!"
        inside     = ( inside[1:] if is_negated else inside ).replace("\\", "\\\\")
        return f"[{'^/' if is_negated else ''}{inside}]"
