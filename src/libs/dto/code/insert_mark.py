# Python imports
from random import getrandbits
from dataclasses import dataclass, field

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

# Application imports



@dataclass
class InsertMark:
    mark_id: str        = field(default_factory = lambda: f"{getrandbits(128):032x}")
    is_selection: bool  = False
    left_gravity: bool  = False
    start: Gtk.TextMark = field(init = False)
    end: Gtk.TextMark   = field(init = False)

    def __post_init__(self):
        self.start = Gtk.TextMark.new(f"multi-insert-start-{self.mark_id}", self.left_gravity)
        self.end   = Gtk.TextMark.new(f"multi-insert-end-{self.mark_id}", self.left_gravity)
