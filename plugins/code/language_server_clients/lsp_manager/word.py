# Python imports

# Lib imports

# Application imports
from .dto import Spot



def is_word_char(char: str) -> bool:
    return char.isalnum() or char == "_"

def get_spot(buffer, itr) -> Spot:
    """ Note: Gtk's own words end at '_', so they can't be used here. """
    start = itr.copy()
    while start.backward_char():
        if is_word_char( start.get_char() ): continue

        start.forward_char()
        break

    before = start.copy()
    return Spot(
        buffer      = buffer,
        line        = start.get_line(),
        column      = start.get_line_offset(),
        prefix      = buffer.get_text(start, itr, True),
        char_before = before.get_char() if before.backward_char() else ""
    )
