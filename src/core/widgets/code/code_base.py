# Python imports
import base64

# Lib imports
from gi.repository import GLib

# Application imports
from plugins import plugins_controller

from libs.controllers.controller_manager import ControllerManager
from libs.event_factory import Event_Factory

from .controllers.editing_controller import EditingController
from .controllers.files_controller import FilesController
from .controllers.commands_controller import CommandsController
from .controllers.completion_controller import CompletionController
from .controllers.views.source_views_controller import SourceViewsController



class CodeBase:
    def __init__(self):
        super(CodeBase, self).__init__()

        self.controller_manager: ControllerManager = ControllerManager()

        self._subscribe_to_events()
        self._load_controllers()


    def _subscribe_to_events(self):
        event_system.subscribe("handle-file", self._load_ipc_file)
        event_system.subscribe("handle-files", self._load_ipc_files)
        event_system.subscribe("get-current-buffer-pipe", self._get_current_buffer_pipe)
        event_system.subscribe("update-current-buffer-pipe", self._update_current_buffer_pipe)

    def _load_controllers(self):
        editing_controller      = EditingController()
        files_controller        = FilesController(
            editing_controller = editing_controller
        )
        commands_controller     = CommandsController()
        completion_controller   = CompletionController()
        source_views_controller = SourceViewsController()

        self.controller_manager.register_controller("editing", editing_controller)
        self.controller_manager.register_controller("files", files_controller)
        self.controller_manager.register_controller("commands", commands_controller)
        self.controller_manager.register_controller("completion", completion_controller)
        self.controller_manager.register_controller("source_views", source_views_controller)
        self.controller_manager.register_controller("plugins", plugins_controller)
        self.controller_manager.register_controller("widgets", widget_registery)

    def create_source_view(self):
        scrolled_win, \
        source_view   = self.controller_manager["source_views"].create_source_view()
        self.controller_manager["completion"].register_completer(
            source_view.get_completion()
        )

        return scrolled_win, source_view

    def first_map_load(self):
        self.controller_manager["source_views"].first_map_load()

    def _load_ipc_file(self, fpath: str):
        active_view = self.controller_manager["source_views"].signal_mapper.active_view
        uris        = [ f"file://{fpath}" ]
        active_view._on_uri_data_received(uris)

    def _load_ipc_files(self, uris: list):
        active_view = self.controller_manager["source_views"].signal_mapper.active_view
        active_view._on_uri_data_received(uris)

    def _get_current_buffer_pipe(self):
        active_view = self.controller_manager["source_views"].signal_mapper.active_view
        buffer      = active_view.get_buffer()

        return buffer.get_text(
            buffer.get_start_iter(),
            buffer.get_end_iter()
        )

    def _update_current_buffer_pipe(self, data: str):
        if not data: return

        def do_update_current_buffer_pipe(data: str):
            data        = base64.b64decode(data).decode()
            active_view = self.controller_manager["source_views"].signal_mapper.active_view
            buffer      = active_view.get_buffer()

            event = Event_Factory.create_event(
                "edit_ranges",
                view          = active_view,
                buffer        = buffer,
                ranges        = [ (0, buffer.get_char_count(), data) ],
                cursor_offset = len(data),
                reason        = "pipe"
            )
            self.controller_manager.message_to("editing", event)

        GLib.idle_add(do_update_current_buffer_pipe, data)
