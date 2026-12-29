# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class RequestDiagnosticsEvent(CodeEvent):
    """ Asks all sources to send an 'UpdatedDiagnosticsEvent' for what they have. """
    ...
