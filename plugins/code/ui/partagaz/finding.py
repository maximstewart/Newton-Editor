# Python imports
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlparse

# Lib imports

# Application imports



SEVERITIES: dict[int, tuple[str, str]] = {
    1: ("Error",   "#c84646"),
    2: ("Warning", "#ffa500"),
    3: ("Info",    "#6fa8dc"),
    4: ("Hint",    "#9aa5b1")
}



@dataclass
class Finding:
    """ One finding. 'diagnostic' is kept as sent since asking for fixes needs it. """
    source: str      = ""
    uri: str         = ""
    diagnostic: dict = field(default_factory = lambda: {})

    @property
    def severity(self) -> int:
        # Note: Sources may leave it out, so assume the worst.
        severity = self.diagnostic.get("severity")
        return severity if severity in SEVERITIES else 1

    @property
    def start(self) -> tuple[int, int]:
        start = self.diagnostic["range"]["start"]
        return start["line"], start["character"]

    @property
    def message(self) -> str:
        return self.diagnostic.get("message", "").strip()

    @property
    def fpath(self) -> str:
        return unquote( urlparse(self.uri).path )

    @property
    def location(self) -> str:
        return f"{Path(self.fpath).name}:{self.start[0] + 1}"

    @property
    def origin(self) -> str:
        """ What found it, such as 'pyflakes', and its code if there is one. """
        name = self.diagnostic.get("source") or self.source
        code = self.diagnostic.get("code")

        return name if code in (None, "") else f"{name} ({code})"
