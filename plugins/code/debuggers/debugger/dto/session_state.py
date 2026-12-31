# Python imports
from enum import Enum

# Lib imports

# Application imports



class SessionState(Enum):
    STARTING: int = 0
    RUNNING: int  = 1
    STOPPED: int  = 2
    ENDED: int    = 3
