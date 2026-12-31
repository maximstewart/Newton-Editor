# Python imports
import re

# Lib imports

# Application imports



class SubstitutionException(Exception):
    ...



def is_delimiter(char: str) -> bool:
    return bool(char) and not char.isalnum() and not char in " \\_"

def split_fields(text: str, delimiter: str, count: int) -> list[str]:
    """ Up to 'count' fields. A delimiter after a backslash doesn't end one. """
    fields     = [""]
    is_escaped = False

    for char in text:
        if char == delimiter and not is_escaped and len(fields) < count:
            fields.append("")
            continue

        fields[-1] += char
        is_escaped  = char == "\\" and not is_escaped

    return fields

def unescape(text: str, delimiter: str, char: str) -> str:
    """ Puts 'char' in place of delimiters after a backslash. """
    # Note: Goes by pairs, so that the second backslash of '\\\\' isn't taken for one.
    return re.sub(
        r"\\.", lambda match: char if match[0][1] == delimiter else match[0], text
    )

def to_regex(pattern: str, delimiter: str, flags: int = 0) -> re.Pattern:
    if not pattern: raise SubstitutionException("There is nothing to search for")

    try:
        return re.compile( unescape(pattern, delimiter, re.escape(delimiter)), flags )
    except (re.error, OverflowError, RecursionError) as e:
        raise SubstitutionException(f"The pattern isn't a valid regex: {e}")
