# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class ClientCallbacks:
    """ What a client's page calls. All get the language's id. """
    on_start: callable  = None
    on_stop: callable   = None
    # Note: These also get the path of the project.
    on_add: callable    = None
    on_forget: callable = None
