# Python imports

# Lib imports
import gi
gi.require_version('GtkSource', '4')
from gi.repository import GObject
from gi.repository import GtkSource

# Application imports
from .mixins.insert_marker_manager_mixin import Gtk, InsertMark, InsertMarkerManagerMixin



class SourceBuffer(GtkSource.Buffer, InsertMarkerManagerMixin):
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

        self.insert_marks: list[InsertMark] = []

        self.is_processing_completion: bool = False
        self.is_multi_insert: bool          = False

        self._create_tags()


    def __del__(self):
        if hasattr(self, "_handler_ids"):
            self._clear_handler_ids()

    def _clear_handler_ids(self):
        for handle_id in self._handler_ids.values():
            self.disconnect(handle_id)

        self._handler_ids.clear()

    def _block_handler(self, name: str):
        self.handler_block(self._handler_ids[name])

    def _unblock_handler(self, name: str):
        self.handler_unblock(self._handler_ids[name])

    def _create_tags(self):
        # TODO: make configurable
        self.insert_marker_highlight_key = "insert-marker-highlight"
        self.create_tag(
            self.insert_marker_highlight_key,
            background = "rgba(111, 168, 220, 0.64)",
            foreground = "#ffffff"
        )

        self.search_highlight_key = "search-highlight"
        self.create_tag(
            self.search_highlight_key,
            background = "yellow",
            foreground = "black"
        )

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

    def set_is_multi_insert(self, is_multi_insert: bool):
        self.is_multi_insert = is_multi_insert

        if not self.is_multi_insert:
            self.clear_insert_marks()
            self._leader_mark = None

    def buffer_action_as_user(self, method: str | callable, *args, **kwargs):
        try:
            self.begin_user_action()

            if isinstance(method, str):
                return getattr(self, method)(*args, **kwargs)

            return method(*args, **kwargs)
        except Exception as e:
            logger.exception(e)
        finally:
            self.end_user_action()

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
