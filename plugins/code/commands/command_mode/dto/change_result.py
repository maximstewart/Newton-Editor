# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .file_change import FileChange



@dataclass
class ChangeResult:
    """ The changes that were made, and the path and reason of those that weren't. """
    done: list[FileChange] = field(default_factory = lambda: [])
    failed: list[tuple]    = field(default_factory = lambda: [])

    def add(self, change: FileChange, reason: str):
        """ It was made if there is no reason. """
        self.failed.append( (change.path, reason) ) if reason else self.done.append(change)
