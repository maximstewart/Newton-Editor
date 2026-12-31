# Python imports

# Lib imports
import gi

gi.require_version("Gtk", "3.0")

from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types
from plugins.plugin_types import PluginCode

from .fold_types import FOLD_NODES
from .folding_actions import collapse_range
from .folding_engine import get_folding_ranges
from .gutter_renderer import setup_gutter



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.view = None


    def _controller_message(self, event):
        if isinstance(event, Code_Event_Types.FocusedViewEvent):
            self.view = event.view

            if not hasattr(self.view, "fold_renderer"):
                setup_gutter(self.view)

            event = Event_Factory.create_event(
                "get_file", buffer = self.view.get_buffer()
            )
            self.emit_to("files", event)

            self.show_folds(event.response)
        elif isinstance(event, Code_Event_Types.TextChangedEvent):
            if not self.view: return
            if event.file.ftype not in FOLD_NODES: return
            if not hasattr(event.file, "ast"): return

            self.schedule_update(event.file, self.view)
        elif isinstance(event, Code_Event_Types.FileTypeChangedEvent):
            # Note: The 'ast' gets made on this event too, maybe after us.
            GLib.idle_add(self._on_type_changed, event.file)

    def _on_type_changed(self, file) -> bool:
        if not self.view or not hasattr(self.view, "fold_renderer"): return False
        if not hasattr(file, "buffer"):               return False
        if not self.view.get_buffer() == file.buffer: return False

        self.show_folds(file)
        self.view.fold_renderer.queue_draw()

        return False

    def load(self):
        event = Event_Factory.create_event("get_source_views")
        self.emit_to("source_views", event)

        for view in event.response or []:
            setup_gutter(view)

    def unload(self):
        event = Event_Factory.create_event("get_source_views")
        self.emit_to("source_views", event)

        for view in event.response or []:
            if not hasattr(view, "fold_renderer"): continue

            view.fold_renderer.disconnect(view.fold_renderer.query_data_id)
            view.disconnect(view.collapse_click_id)

            gutter = view.get_gutter(Gtk.TextWindowType.LEFT)
            gutter.remove(view.fold_renderer)

            del view.fold_renderer

    def run(self):
        ...

    def show_folds(self, file):
        if not file: return
        if file.ftype not in FOLD_NODES or not hasattr(file, "ast"):
            self.view.fold_start_set = {}
            return

        buffer = file.buffer
        if not buffer.get_tag_table().lookup("invisible"):
            tag = buffer.create_tag("invisible")
            tag.set_property("invisible", True)

        self.update_gutter(file, self.view)

    def schedule_update(self, file, view, delay=250):
        if hasattr(view, "fold_update_source") and view.fold_update_source:
            GLib.source_remove(view.fold_update_source)

        def callback():
            # Note: It's gone if the file got a type that can't be folded since.
            if hasattr(file, "ast"): self.update_gutter(file, view)

            if hasattr(view, "fold_renderer"):
                view.fold_renderer.queue_draw()

            view.fold_update_source = None
            return False

        view.fold_update_source = GLib.timeout_add(delay, callback)

    def update_gutter(self, file, view):
        view.fold_starts    = get_folding_ranges(file.ftype, file.ast)
        view.fold_start_set = {
            fold["start_line"] for fold in view.fold_starts
        }
