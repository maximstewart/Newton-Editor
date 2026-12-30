# Python imports
import os

# Lib imports

# Application imports
from .file_history import FileHistory



class ClosedSearch:
    """ Lists closed files in Telescope, newest first. """

    def __init__(self, history: FileHistory):
        super(ClosedSearch, self).__init__()

        self._history: FileHistory = history


    def search(self, request):
        request.add([
            {
                "label": path.replace(os.path.expanduser("~"), "~", 1),
                "path":  path
            }
            for path in self._history.get_all()
        ])
        request.finish()

    def stop(self):
        ...

    def activate(self, item: dict) -> bool:
        """ Takes it out of the history, and leaves opening it to Telescope. """
        self._history.remove( item["path"] )
        return False
