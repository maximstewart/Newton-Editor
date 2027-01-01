# Python imports
from dataclasses import dataclass
from datetime import datetime

# Lib imports

# Application imports



@dataclass
class Commit:
    """
        A change to the file.
        parent: Empty for the first commit.
        before: The file's path in the parent, from the root of the repository.
        after:  Same for the commit itself.
    """
    id: str              = ""
    short_id: str        = ""
    parent: str          = ""
    author: str          = ""
    time: datetime       = None
    message: str         = ""
    before: str          = ""
    after: str           = ""
    # Note: What's in the editor, so there's only the message.
    is_uncommitted: bool = False


    def get_title(self) -> str:
        return self.message.split("\n", 1)[0]

    def get_origin(self) -> str:
        """ Such as 'Alice, 3/21/26, 2:16 PM'. """
        if self.is_uncommitted: return ""

        time = self.time
        half = "AM" if time.hour < 12 else "PM"
        return (
            f"{self.author}, {time.month}/{time.day}/{time:%y}, "
            f"{time.hour % 12 or 12}:{time:%M} {half}"
        )
