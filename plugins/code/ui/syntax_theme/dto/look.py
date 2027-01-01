# Python imports
from dataclasses import dataclass

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from .theme import Theme



@dataclass
class Look:
    """
        A theme that's ready to use.
        scheme:       With colors for code, for files that GtkSource highlights.
        plain_scheme: Without them, for files that we do.
    """
    theme: Theme                        = None
    scheme: GtkSource.StyleScheme       = None
    plain_scheme: GtkSource.StyleScheme = None
