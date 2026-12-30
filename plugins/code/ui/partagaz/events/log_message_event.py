# Python imports
from dataclasses import dataclass
import logging

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class LogMessageEvent(CodeEvent):
    """ Something worth telling the user. 'level' is one from Python's 'logging'. """
    source: str  = ""
    level: int   = logging.INFO
    message: str = ""
