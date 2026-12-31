# Python imports
from dataclasses import replace

# Lib imports

# Application imports
from libs.event_factory import Event_Factory

from ..dto import Adapter, Frame
from .addresses import get_identity
from .file_opener import FileOpener



class LibraryFiles:
    """
        Code of libraries that only the server has. Each gets a tab, but no file, so
        that nothing else takes it for a part of the project. Language clients can
        open some too, which have the same 'library_uri' and 'library_type'.
    """

    def __init__(self, file_opener: FileOpener):
        super(LibraryFiles, self).__init__()

        self._file_opener: FileOpener = file_opener
        # Note: What was asked for last, until it's shown.
        self._wanted: Frame           = None


    def get_all(self) -> list:
        return [
            file for file in self._file_opener.get_all_files()
            if hasattr(file, "library_uri") and file.fpath == "buffer"
        ]

    def has_buffer(self, buffer) -> bool:
        return any(file.buffer is buffer for file in self.get_all())

    def is_loaded(self, address: str) -> bool:
        return bool( self._get_file(address) )

    def show(self, frame: Frame, adapter: Adapter, on_shown: callable):
        """
            'on_shown' gets the buffer, and what to tell the user or an empty text.
            There's no buffer if it couldn't go to the line.
        """
        self._wanted = frame

        def on_text(text: str, error: str):
            if not self._wanted is frame: return

            if not text:
                self._wanted = None
                on_shown(None, f"Couldn't get the source: {error or 'There is none'}")
                return

            self._add(frame, text, adapter)
            self._go_to(frame, adapter, on_shown)

        if self.is_loaded(frame.address):
            self._go_to(frame, adapter, on_shown)
            return

        adapter.handler.get_source(frame.address, on_text)

    def cancel(self) -> bool:
        """ Returns True if there was something to wait for. """
        is_waiting   = bool(self._wanted)
        self._wanted = None

        return is_waiting

    def has_lines(self, file, adapter: Adapter) -> bool:
        """ If its lines are the ones that the server means. """
        text = file.buffer.get_text( *file.buffer.get_bounds(), True )
        return adapter.get("has_same_lines", lambda text: True)(text)

    def protect(self, file):
        """ Edits would only move the breakpoints to other lines. """
        tag = file.buffer.create_tag(None, editable = False)
        file.buffer.apply_tag( tag, *file.buffer.get_bounds() )

    def _get_file(self, address: str):
        identity = get_identity(address)
        return next(
            ( file for file in self.get_all() if get_identity(file.library_uri) == identity ),
            None
        )

    def _go_to(self, frame: Frame, adapter: Adapter, on_shown: callable):
        self._wanted = None
        file         = self._get_file(frame.address)

        if self.has_lines(file, adapter):
            self._file_opener.show(file, frame)
            on_shown(file.buffer, "")
            return

        self._file_opener.show( file, replace(frame, line = 0) )
        on_shown(
            None, f"The lines of '{file.fname}' aren't known, as it had to be decompiled"
        )

    def _add(self, frame: Frame, text: str, adapter: Adapter):
        view = self._file_opener.get_active_view()
        file = view.command.exec("new_file")

        file._load_data(text)
        file.buffer.set_language(
            view.language_manager.guess_language(frame.source_name, None)
        )

        # Note: Set last, as files with a name are looked for on the disk while loading.
        file.fname        = frame.source_name
        file.library_uri  = frame.address
        file.library_type = adapter.file_types[0]

        # Note: Has the tab show the name, and the breakpoints be shown.
        file.emit( Event_Factory.create_event("file_path_set", file = file) )
        view.command.exec("update_info_bar")
