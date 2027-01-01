# Python imports
import re

# Lib imports

# Application imports



# Note: Gtk starts a new line at these too, but git doesn't.
OTHER_ENDS = re.compile("[\r\u2029]")



def normalize(text: str) -> str:
    """ Line ends depend on the settings of git, so they aren't compared. """
    return OTHER_ENDS.sub( " ", text.replace("\r\n", "\n") )
