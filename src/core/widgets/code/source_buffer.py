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
        self.is_processing_completion: bool = False
        self.revision: int                 = 0
        self.edit_coordinator              = None
        self.marker_manager                = None

        self.connect("changed", self._on_changed_revision)

        self.create_tag(
            "search-highlight",
            background = "yellow",
            foreground = "black"
        )


    def _on_changed_revision(self, buffer):
        self.revision += 1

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

    def block_changed_signal(self):
        self._block_handler("changed")

    def block_changed_after_signal(self):
        self._block_handler("after_changed")

    def block_insert_after_signal(self):
        self._block_handler("after_insert_text")

    def block_modified_changed_signal(self):
        self._block_handler("modified_changed")

    def block_delete_range(self):
        self._block_handler("delete_range")

    def unblock_changed_signal(self):
        self._unblock_handler("changed")

    def unblock_changed_after_signal(self):
        self._unblock_handler("after_changed")

    def unblock_insert_after_signal(self):
        self._unblock_handler("after_insert_text")

    def unblock_modified_changed_signal(self):
        self._unblock_handler("modified_changed")

    def unblock_delete_range(self):
        self._unblock_handler("delete_range")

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
