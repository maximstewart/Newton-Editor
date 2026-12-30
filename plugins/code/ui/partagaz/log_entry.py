# Python imports
from dataclasses import dataclass, field
from datetime import datetime
import logging

# Lib imports

# Application imports
from .finding import SEVERITIES



@dataclass
class LogEntry:
    """ One line of the log. 'level' is one from Python's 'logging'. """
    source: str    = ""
    level: int     = logging.INFO
    message: str   = ""
    time: datetime = field(default_factory = datetime.now)

    @property
    def severity(self) -> tuple[str, str]:
        """ Name and color. """
        if self.level >= logging.ERROR:   return SEVERITIES[1]
        if self.level >= logging.WARNING: return SEVERITIES[2]

        return SEVERITIES[3]

    @property
    def is_problem(self) -> bool:
        return self.level >= logging.WARNING

    @property
    def summary(self) -> str:
        return self.message.strip().split("\n")[0]

    def __str__(self) -> str:
        name, _ = self.severity
        return f"{self.time:%H:%M:%S} {name} {self.source}: {self.message.strip()}"
