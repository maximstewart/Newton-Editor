# Python imports
import os

# Lib imports
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import Gtk
from gi.repository import GLib
from gi.repository import GtkSource
from gi.repository import Gio

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from .source_buffer import SourceBuffer
from .edit_coordinator import TextEditCoordinator
from .edit_intent import commit_native_insert_mirror



class SourceFile(GtkSource.File):
    def __init__(self):
        super(SourceFile, self).__init__()

        self.encoding: str        = "UTF-8"
        self.fname: str           = "buffer"
        self.fpath: str           = "buffer"
        self.ftype: str           = "buffer"
        self.was_deleted: bool    = False
        self.buffer: SourceBuffer = SourceBuffer()
        self.edit_coordinator: TextEditCoordinator \
            = TextEditCoordinator(self.buffer, self)
        self.buffer.edit_coordinator = self.edit_coordinator

        self._native_insert_active    = False
        self._native_modified_changed = False
        self._native_flush_scheduled  = False
        self._pending_native_inserts: list[dict] = []

        self._set_signals()


    def _set_signals(self):
        self.buffer.set_signals(
            self._changed,
            self._after_changed,
            self._mark_set,
            self._insert_text,
            self._after_insert_text,
            self._modified_changed,
            self._delete_range
        )

    def _changed(self, buffer: SourceBuffer):
        ...

    def _after_changed(self, buffer: SourceBuffer):
        if self._native_insert_active:
            return

        event = Event_Factory.create_event(
            "text_changed",
            file   = self,
            buffer = buffer
        )
        self.emit(event)

    def _insert_text(
        self,
        buffer: SourceBuffer,
        location: Gtk.TextIter,
        text: str, length: int
    ):
        self._native_insert_active = True

        itr = location.copy()
        event = Event_Factory.create_event(
            "text_insert",
            file     = self,
            buffer   = self.buffer,
            revision = buffer.revision,
            offset   = itr.get_offset(),
            line     = itr.get_line(),
            column   = itr.get_line_offset(),
            text     = text,
            length   = len(text)
        )

        self.emit(event)

    def _after_insert_text(
        self,
        buffer: SourceBuffer,
        location: Gtk.TextIter,
        text: str, length: int
    ):
        self._native_insert_active = True

        end_itr   = location.copy()
        start_itr = end_itr.copy()
        start_itr.backward_chars( len(text) )

        self._pending_native_inserts.append({
            "revision": buffer.revision,
            "offset":   start_itr.get_offset(),
            "line":     start_itr.get_line(),
            "column":   start_itr.get_line_offset(),
            "text":     text
        })

        if not self._native_flush_scheduled:
            self._native_flush_scheduled = True
            GLib.idle_add(self._flush_native_inserts)

    def _flush_native_inserts(self):
        self._native_flush_scheduled = False

        pending = self._pending_native_inserts
        self._pending_native_inserts = []

        try:
            for record in pending:
                text = record["text"]
                if not text: continue

                event = Event_Factory.create_event(
                    "text_inserted",
                    file             = self,
                    buffer           = self.buffer,
                    revision         = record["revision"],
                    offset           = record["offset"],
                    line             = record["line"],
                    column           = record["column"],
                    text             = text,
                    length           = len(text),
                    from_transaction = True
                )
                self.emit(event)

                marker_manager = self.buffer.marker_manager
                if marker_manager:
                    commit_native_insert_mirror(
                        self.buffer, text, marker_manager
                    )

                if self._native_modified_changed:
                    self._native_modified_changed = False
                    event = Event_Factory.create_event(
                        "modified_changed",
                        file   = self,
                        buffer = self.buffer
                    )
                    self.emit(event)

                event = Event_Factory.create_event(
                    "text_changed",
                    file   = self,
                    buffer = self.buffer
                )
                self.emit(event)
        finally:
            self._native_insert_active    = False
            self._native_modified_changed = False

        return False

    def _mark_set(
        self,
        buffer: SourceBuffer,
        location: Gtk.TextIter,
        mark: Gtk.TextMark
    ):
        # event = Event_Factory.create_event(
        #     "mark_set",
        #     file = self, buffer = buffer
        # )

        # self.emit(event)
        ...

    def _modified_changed(self, buffer: SourceBuffer):
        if self._native_insert_active:
            self._native_modified_changed = True
            return

        event = Event_Factory.create_event(
            "modified_changed",
            file = self,
            buffer = buffer
        )

        self.emit(event)

    def _delete_range(self, buffer: SourceBuffer, start: Gtk.TextIter, end: Gtk.TextIter):
        start_itr = start.copy()
        end_itr   = end.copy()

        event = Event_Factory.create_event(
            "delete_range",
            file         = self,
            buffer       = buffer,
            revision     = buffer.revision,
            start_offset = start_itr.get_offset(),
            end_offset   = end_itr.get_offset(),
            start_line   = start_itr.get_line(),
            start_column = start_itr.get_line_offset(),
            end_line     = end_itr.get_line(),
            end_column   = end_itr.get_line_offset(),
            text         = buffer.get_text(start_itr, end_itr, True)
        )

        self.emit(event)

    def _write_file(self, gfile: Gio.File):
        if not gfile: return

        with open(gfile.get_path(), 'w') as f:
            start_itr, end_itr = self.buffer.get_bounds()
            text = self.buffer.get_text(start_itr, end_itr, True)

            f.write(text)

        if self.was_deleted:
            self.was_deleted = False
            self.set_location( None )
            self.set_location( gfile )

        return gfile

    def _load_data(self, text: str, is_new: bool = True):
        undo_manager = self.buffer.get_undo_manager()

        self.buffer.suspend_edit_signals()

        def move_insert_to_start():
            start_itr = self.buffer.get_start_iter()
            self.buffer.place_cursor(start_itr)
        undo_manager.begin_not_undoable_action()

        with self.buffer.freeze_notify(): 
            start_itr, end_itr = self.buffer.get_bounds()

            self.buffer.delete(start_itr, end_itr)
            self.buffer.insert(start_itr, text, -1)
            self.is_externally_modified()
            GLib.idle_add(move_insert_to_start)

        undo_manager.end_not_undoable_action()
        self.buffer.set_modified(False)

        if is_new:
            eve = Event_Factory.create_event(
                "loaded_new_file",
                file = self
            )
            self.emit(eve)

        self.buffer.resume_edit_signals()

    def is_externally_modified(self) -> bool:
        if self.fname == "buffer": return

        stat        = os.stat(self.fpath)
        current     = (stat.st_mtime_ns, stat.st_size)
        is_modified = \
            hasattr(self, "last_state") and not current == self.last_state

        self.last_state = current
        return is_modified

    def load_path(self, gfile: Gio.File):
        if not gfile: return
        loaded, contents, etag_out = gfile.load_contents()
        if not loaded: raise Exception("File couldn't be loaded...'")

        # Note:
        # "strict" (default) -> raises an error on invalid bytes
        # "ignore"           -> skips invalid bytes entirely
        # "replace"          -> replaces invalid bytes with �
        # "backslashreplace" -> uses escape sequences like \xFF
        text         = contents.decode("UTF-8", errors = "replace")
        info         = gfile.query_info('standard::content-type', Gio.FileQueryInfoFlags.NONE, None)
        content_type = info.get_content_type()
        self.ftype   = Gio.content_type_get_mime_type(content_type) \
                        .replace("application/", "") \
                        .replace("text/", "") \
                        .replace("x-", "")

        del contents
        self.set_path(gfile)
        logger.debug(f"File content type: {self.ftype}")
        self._load_data(text)

    def set_path(self, gfile: Gio.File):
        if not gfile: return
        self.set_location(gfile)

        self.fpath   = gfile.get_path()
        self.fname   = gfile.get_basename()

        event = Event_Factory.create_event("file_path_set", file = self)
        self.emit(event)

    def reload(self):
        loaded, contents, etag_out = self.get_location().load_contents()
        if not loaded: raise Exception("File couldn't be re-loaded...'")

        text = contents.decode("UTF-8")
        self._load_data(text, False)

    def save(self):
        self._write_file( self.get_location() )

        self.is_externally_modified()
        self.buffer.set_modified(False)
        event = Event_Factory.create_event(
            "saved_file",
            file = self, buffer = self.buffer
        )

        self.emit(event)

    def save_as(self):
        file = event_system.emit_and_await("save-file-dialog")
        if not file: return

        self._write_file(file)
        self.set_path(file)

        return file

    def close(self):
        del self.buffer

    def emit(self, event: Code_Event_Types.CodeEvent):
        ...

    def emit_to(self, controller: str, event: Code_Event_Types.CodeEvent):
        ...
