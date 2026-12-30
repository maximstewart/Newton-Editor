# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class UpdatedDiagnosticsEvent(CodeEvent):
    """
        Everything a source (language server, linter, etc) currently finds wrong
        with a file. Replaces what it sent before. An empty list means it's clean.
        Diagnostics are dicts in the shape of the LSP's 'Diagnostic'.
    """
    source: str       = ""
    uri: str          = ""
    diagnostics: list = field(default_factory = lambda: [])
