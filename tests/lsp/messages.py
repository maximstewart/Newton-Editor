# Python imports
from pathlib import Path

# Lib imports

# Application imports



ERROR: int   = 1
WARNING: int = 2
INFO: int    = 3
HINT: int    = 4



def to_uri(path: Path | str) -> str:
    """ Takes URIs too. """
    return path if "://" in str(path) else Path(path).as_uri()

def get_range(line: int, column: int, end_line: int = None, end_column: int = None) -> dict:
    """ Without an end it's one letter. """
    if end_line is None:   end_line   = line
    if end_column is None: end_column = column + 1

    return {
        "start": { "line": line,     "character": column },
        "end":   { "line": end_line, "character": end_column }
    }

def get_location(path: Path | str, line: int, column: int = 0) -> dict:
    return { "uri": to_uri(path), "range": get_range(line, column) }

def get_diagnostic(severity: int, line: int, column: int, message: str, **more) -> dict:
    diagnostic = { "range": get_range(line, column), "message": message, **more }
    if severity: diagnostic["severity"] = severity

    return diagnostic

def get_edit(path: Path, *edits: tuple[dict, str]) -> dict:
    """ Takes the range and the new text of each. """
    return { "changes": {
        to_uri(path): [ { "range": place, "newText": text } for place, text in edits ]
    } }

def get_error(message: str, code: int = -32603) -> dict:
    return { "code": code, "message": message }
