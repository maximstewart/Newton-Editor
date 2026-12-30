# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class RequestSearchModesEvent(CodeEvent):
    """ Asks plugins that loaded before Telescope to register their searches. """
    ...
