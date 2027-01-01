# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class ShowFileCommitEvent(CodeEvent):
    """
        Opens Git Specter for the file of the view, at one of its commits.

        commit_id: The full one.
        line:      Optional. Which one to show, as its number in that commit. It
                   starts at the first change otherwise.
    """
    commit_id: str = ""
    line: int      = 0
