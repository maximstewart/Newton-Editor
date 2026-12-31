# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory

from ..dto import Frame
from .file_opener import FileOpener



class LibraryFiles:
    """
        Code of libraries that only the server has. Each gets a tab, but no file, so
        that nothing else takes it for a part of the project.
    """

    def __init__(self, file_opener: FileOpener):
        super(LibraryFiles, self).__init__()

        self._file_opener: FileOpener = file_opener
        self._files: dict[str, any]   = {}


    def is_loaded(self, address: str) -> bool:
        return address in self._get_files()

    def has_buffer(self, buffer) -> bool:
        return any(file.buffer is buffer for file in self._get_files().values())

    def add(self, frame: Frame, text: str):
        """ Shows it in the active view. """
        view = self._file_opener.get_active_view()
        if not view: return

        file = view.command.exec("new_file")
        file._load_data(text)
        file.buffer.set_language(
            view.language_manager.guess_language(frame.source_name, None)
        )

        # Note: Set last, as files with a name are looked for on the disk while loading.
        file.fname                 = frame.source_name
        self._files[frame.address] = file

        # Note: Has the tab show the name.
        file.emit( Event_Factory.create_event("file_path_set", file = file) )
        view.command.exec("update_info_bar")

    def open(self, frame: Frame):
        """ Goes to the line of one that's loaded. """
        self._file_opener.show( self._get_files()[frame.address], frame )

    def get_buffer(self, address: str):
        return self._get_files()[address].buffer

    def _get_files(self) -> dict[str, any]:
        """ Without those that the user has closed. """
        loaded      = self._file_opener.get_all_files()
        self._files = {
            address: file for address, file in self._files.items()
            if any(file is item for item in loaded)
        }

        return self._files
