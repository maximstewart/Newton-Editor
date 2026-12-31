# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class RequestModeCommandsEvent(CodeEvent):
    """ Asks plugins that loaded before command mode to register their commands. """
    ...
