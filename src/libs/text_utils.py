# Python imports

# Lib imports

# Application imports



def offset_for_line_col(text: str, line: int, col: int) -> int:
    """Return a character offset for a zero-based line/column pair.

    Uses newline-delimited lines, matching GtkTextBuffer's line model rather
    than Python's broader definition of ``str.splitlines`` boundaries.
    """
    if line < 0: line = 0

    lines = text.split("\n")
    if line >= len(lines):
        return len(text)

    offset    = sum(len(entry) + 1 for entry in lines[:line])
    line_text = lines[line]
    if line_text.endswith("\r"):
        line_text = line_text[:-1]

    col = max(0, min(col, len(line_text)))

    return offset + col
