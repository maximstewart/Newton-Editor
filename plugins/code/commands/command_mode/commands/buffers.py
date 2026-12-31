# Python imports
import os

# Lib imports

# Application imports
from ..dto import ModeRequest
from ..utils import FileOpener
from .file_commands import save



class Quit:
    """ Closes the file. """

    def __init__(self, is_saving: bool = False):
        super(Quit, self).__init__()

        self._is_saving: bool = is_saving


    def run(self, request: ModeRequest):
        if not request.args in ["", "!"]:
            request.fail(f"Not known: {request.args}")
            return

        file = request.view.command.get_file(request.view)
        if self._is_saving and not self._save(file, request): return

        if file.buffer.get_modified() and not request.args:
            request.fail("There are unsaved changes. ':q!' drops them, and ':wq' saves them")
            return

        name = file.fname
        request.view.command.exec("close_file")
        request.show(f"Closed '{name}'")

    def _save(self, file, request: ModeRequest) -> bool:
        if os.path.isabs(file.fpath): return save(file, request)

        # Note: Asks for a name, which can be cancelled.
        request.view.command.exec("save_file")
        if os.path.isabs(file.fpath): return True

        request.fail("It wasn't saved, so it's still open")
        return False



class SwitchFile:
    """ Goes to the next file that's open, or the previous one. """

    def __init__(self, step: int, file_opener: FileOpener, get_files: callable):
        super(SwitchFile, self).__init__()

        self._step: int               = step
        self._file_opener: FileOpener = file_opener
        self._get_files: callable     = get_files


    def run(self, request: ModeRequest):
        buffers = [ file.buffer for file in self._get_files() ]
        if len(buffers) < 2:
            request.show("There is no other file")
            return

        index  = buffers.index( request.view.get_buffer() )
        buffer = buffers[ (index + self._step) % len(buffers) ]

        self._file_opener.open({ "buffer": buffer })
