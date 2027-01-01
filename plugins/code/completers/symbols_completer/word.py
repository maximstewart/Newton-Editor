# Python imports

# Lib imports

# Application imports
from .dto import Spot



def get_spot(itr) -> Spot:
    """ Note: Gtk's own words end at '_', so they can't be used here. """
    buffer = itr.get_buffer()
    start  = itr.copy()
    start.set_line_offset(0)

    text  = buffer.get_text(start, itr, True)
    count = 0
    while count < len(text) and ( text[-count - 1].isalnum() or text[-count - 1] == "_" ):
        count += 1

    column = len(text) - count
    return Spot(
        buffer = buffer,
        line   = itr.get_line(),
        column = column,
        prefix = text[column:],
        before = text[:column]
    )
