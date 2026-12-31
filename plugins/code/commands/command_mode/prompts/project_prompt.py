# Python imports

# Lib imports

# Application imports
from ..dto import FileChange, ModeRequest



class ProjectPrompt:
    """ Asks if all of the changes that were listed should be made. """

    # Note: Another command can be typed instead, which drops this one.
    is_taking_keys: bool = False

    def __init__(self, request: ModeRequest, files: list[FileChange], on_accept: callable):
        super(ProjectPrompt, self).__init__()

        self._request: ModeRequest    = request
        self._files: list[FileChange] = files
        self._on_accept: callable     = on_accept


    def get_text(self) -> str:
        count = sum( len(file.edits) for file in self._files )
        total = len(self._files)

        return f"Replace {count} in {total} file{'' if total == 1 else 's'}? " \
            "Enter to replace, Escape to cancel"

    def start(self):
        ...

    def accept(self):
        self._on_accept(self._request, self._files)

    def cancel(self):
        self._request.show("Cancelled, nothing was replaced")
