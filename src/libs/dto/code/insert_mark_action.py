# Python imports
from random import getrandbits
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class InsertMarkAction:
    is_forward:      bool = False
    is_selection:    bool = False
    leader_only:     bool = False
    keep_offset:     bool = False
    forward_action:  str  = ""
    backward_action: str  = ""
