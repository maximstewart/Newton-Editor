# Python imports
import os

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import ModeRequest



def save(file, request: ModeRequest) -> bool:
    try:
        file.save()
    except (OSError, UnicodeEncodeError, GLib.Error) as e:
        request.fail(f"Couldn't save '{file.fname}': {e}")
        return False

    return True



class Write:
    """ Saves the file. """

    def run(self, request: ModeRequest):
        file = request.view.command.get_file(request.view)

        # Note: Asks for a name.
        if not os.path.isabs(file.fpath):
            request.view.command.exec("save_file")
            return

        if save(file, request): request.show(f"Saved '{file.fpath}'")



class WriteAll:
    """ Saves all files that were changed. """

    def __init__(self, get_files: callable):
        super(WriteAll, self).__init__()

        self._get_files: callable = get_files


    def run(self, request: ModeRequest):
        changed = [ file for file in self._get_files() if file.buffer.get_modified() ]
        named   = [ file for file in changed if os.path.isabs(file.fpath) ]
        saved   = [ file for file in named if save(file, request) ]
        unnamed = len(changed) - len(named)

        request.show(f"Saved {len(saved)} file{'' if len(saved) == 1 else 's'}")
        if unnamed:
            request.show(f"Not saved, as they have no name yet: {unnamed}")
