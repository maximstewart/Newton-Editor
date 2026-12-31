# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class VariableCallbacks:
    """
        get_variables: Gets a reference, and what to call with the variables.
        evaluate:      Gets an expression, and what to call with the variable.
        set_value:     Gets a variable, and its new value.
        on_watch:      Gets an expression to watch.
        on_unwatch:    Gets an expression to not watch anymore.
    """
    get_variables: callable = None
    evaluate: callable      = None
    set_value: callable     = None
    on_watch: callable      = None
    on_unwatch: callable    = None
