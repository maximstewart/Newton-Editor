# Python imports
import re

# Lib imports

# Application imports
from .line_change import LineChange



FLAGS: str        = "gic"
# Note: The same ones as Gtk, as line numbers have to match.
LINE_END          = re.compile(r"\r\n|[\n\r\u2029]")
SPECIAL           = re.compile(r"[\\.^$*+?{}\[\]|()]")
BOM: str          = "\ufeff"
ESCAPES: dict     = { "n": "\n", "t": "\t" }



class SubstitutionException(Exception):
    ...



class Substitution:
    """ Works out what 's/old/new/flags' changes in a text, line by line. """

    def __init__(self, text: str):
        """ Takes what's after the 's'. """
        super(Substitution, self).__init__()

        self._regex: re.Pattern      = None
        self._parts: list[str | int] = []
        # Note: Set if there is nothing special in the pattern, as that's faster.
        self._literal: str           = ""
        self.is_global: bool         = False
        self.is_confirming: bool     = False

        self._parse(text)


    def _parse(self, text: str):
        delimiter = text[:1]
        if not delimiter or delimiter.isalnum() or delimiter in " \\_":
            raise SubstitutionException("It has to look like: s/old/new/")

        fields = self._split(text[1:], delimiter)
        if len(fields) < 2: raise SubstitutionException("The new text is missing: s/old/new/")

        old, new, flags = [ *fields, "" ][:3]
        flags           = flags.strip()
        unknown         = flags.strip(FLAGS)

        if not old: raise SubstitutionException("There is nothing to search for")
        if unknown: raise SubstitutionException(f"Unknown flag: {unknown[0]}")

        self.is_global     = "g" in flags
        self.is_confirming = "c" in flags

        escaped = f"\\{delimiter}"
        old     = self._unescape( old, escaped, re.escape(delimiter) )

        try:
            self._regex = re.compile(old, re.IGNORECASE if "i" in flags else 0)
        except (re.error, OverflowError, RecursionError) as e:
            raise SubstitutionException(f"The pattern isn't a valid regex: {e}")

        if not SPECIAL.search(old) and not "i" in flags: self._literal = old
        self._parts = self._parse_new( self._unescape(new, escaped, delimiter) )

    def _split(self, text: str, delimiter: str) -> list[str]:
        """ Up to three fields. A delimiter after a backslash doesn't end one. """
        fields     = [""]
        is_escaped = False

        for char in text:
            if char == delimiter and not is_escaped and len(fields) < 3:
                fields.append("")
                continue

            fields[-1] += char
            is_escaped  = char == "\\" and not is_escaped

        return fields

    def _unescape(self, text: str, escaped: str, char: str) -> str:
        # Note: Goes by pairs, so that the second backslash of '\\\\' isn't taken for one.
        return re.sub(
            r"\\.", lambda match: char if match[0] == escaped else match[0], text
        )

    def _parse_new(self, new: str) -> list[str | int]:
        """ Groups become numbers. """
        parts = []

        for text, char in re.findall(r"([^\\]+)|\\(.?)", new):
            if char.isdecimal() and char.isascii():
                if int(char) > self._regex.groups:
                    raise SubstitutionException(f"The pattern has no group {char}")

                parts.append( int(char) )
                continue

            parts.append( text or ESCAPES.get(char, char or "\\") )

        return parts

    def _expand(self, match: re.Match) -> str:
        return "".join(
            part if isinstance(part, str) else match[part] or "" for part in self._parts
        )

    def find(self, text: str, first: int = 0, last: int = None) -> list[LineChange]:
        """ Returns the lines that change, from the first up to the last one. """
        if self._literal and not self._literal in text: return []

        changes = []
        start   = 0
        line    = 0

        while last is None or line <= last:
            line_end = LINE_END.search(text, start)
            end      = line_end.start() if line_end else len(text)

            if line >= first:
                change = self._find_in_line( line, start, text[start:end] )
                if change: changes.append(change)

            if not line_end: break
            start = line_end.end()
            line += 1

        return changes

    def _find_in_line(self, line: int, start: int, text: str) -> LineChange:
        # Note: Isn't part of the text, but '^' would come before it.
        if start == 0 and text.startswith(BOM):
            start = 1
            text  = text[1:]

        edits = []
        for match in self._regex.finditer(text):
            new = self._expand(match)
            if not new == match[0]:
                edits.append( (start + match.start(), start + match.end(), new) )

            if not self.is_global: break

        return LineChange(line, start, text, edits) if edits else None
