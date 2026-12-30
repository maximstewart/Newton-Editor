# Python imports
import os

# Lib imports

# Application imports



class ClosedSearch:
    """ Lists closed files in Telescope, newest first. """

    def __init__(self, history: list[str]):
        super(ClosedSearch, self).__init__()

        self._history: list[str] = history


    def search(self, request):
        paths = dict.fromkeys( reversed(self._history) )

        request.add([
            {
                "label": path.replace(os.path.expanduser("~"), "~", 1),
                "path":  path
            }
            for path in paths if os.path.isfile(path)
        ])
        request.finish()

    def stop(self):
        ...

    def activate(self, item: dict) -> bool:
        """ Takes it out of the history, and leaves opening it to Telescope. """
        self._history[:] = [ path for path in self._history if not path == item["path"] ]
        return False
