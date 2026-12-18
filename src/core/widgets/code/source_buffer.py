# Python imports

# Lib imports
import gi
gi.require_version('GtkSource', '4')
from gi.repository import GtkSource

# Application imports



class SourceBuffer(GtkSource.Buffer):
    def __init__(self):
        super(SourceBuffer, self).__init__()

        self._handler_ids: dict[str, int] = {}
        self._edit_signal_names: tuple[str, ...] = (
            "changed",
            "after_changed",
            "insert_text",
            "after_insert_text",
            "modified_changed",
            "delete_range",
        )
        self.revision: int                 = 0
        self.edit_revision: int            = 0
        self.edit_coordinator              = None
        self.marker_manager                = None
        self.is_in_history_action: bool    = False

        self.connect("changed", self._on_changed_revision)

        self.create_tag(
            "search-highlight",
            background = "yellow",
            foreground = "black"
        )


    def _on_changed_revision(self, buffer):
        self.revision += 1

    def bump_edit_revision(self) -> int:
        self.edit_revision += 1
        return self.edit_revision

    # NOTE: What if we don't pass in signal mehod handlers? We handle these on the buffer as state changes or something.
    # THEN from SourceFile bind events that this buffer call/trigger. SourceFile could set flags on this buffer
    # that we then act upon for when to process actual edits. I.E. default 'insert-text' is return True to suppres
    # but calls a SourceFile event to actually process then insert changes. Then sets flag to allow edit here....
    def set_signals(
        self,
        _changed,
        _after_changed,
        _mark_set,
        _insert_text,
        _after_insert_text,
        _modified_changed,
        _delete_range,
    ):

        self._handler_ids = {
            "changed":           self.connect("changed",           _changed),
            "after_changed":     self.connect_after("changed",     _after_changed),
            "mark_set":          self.connect("mark-set",          _mark_set),
            "insert_text":       self.connect("insert-text",       _insert_text),
            "after_insert_text": self.connect_after("insert-text", _after_insert_text),
            "modified_changed":  self.connect("modified-changed",  _modified_changed),
            "delete_range":      self.connect("delete-range",      _delete_range)
        }

    def _block_handler(self, name: str):
        handler_id = self._handler_ids.get(name)
        if handler_id is not None:
            self.handler_block(handler_id)

    def _unblock_handler(self, name: str):
        handler_id = self._handler_ids.get(name)
        if handler_id is not None:
            self.handler_unblock(handler_id)

    def suspend_edit_signals(self):
        for name in self._edit_signal_names:
            self._block_handler(name)

    def resume_edit_signals(self):
        for name in self._edit_signal_names:
            self._unblock_handler(name)

    def clear_signals(self):
        for handle_id in self._handler_ids.values():
            self.disconnect(handle_id)

        self._handler_ids.clear()

    def __del__(self):
        if hasattr(self, "_handler_ids"):
            self.clear_signals()
