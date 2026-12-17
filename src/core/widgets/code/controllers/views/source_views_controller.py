# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

# Application imports
from libs.controllers.controller_base import ControllerBase
from libs.event_factory import Event_Factory, Code_Event_Types

from libs.dto.states import SourceViewStates

from ...source_view import SourceView

from .marker_manager import MarkerManager
from .state_manager import SourceViewStateManager
from .signal_mapper import SourceViewSignalMapper



class SourceViewsController(ControllerBase, list):
    def __init__(self):
        super(SourceViewsController, self).__init__()

        self.state_manager: SourceViewStateManager = SourceViewStateManager()
        self.signal_mapper: SourceViewSignalMapper = SourceViewSignalMapper()

        self.signal_mapper.bind_emit(self.emit)
        self.signal_mapper.set_state_manager(self.state_manager)


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, Code_Event_Types.CreateSourceViewEvent):
            event.response = self.create_source_view(event.state)
        elif isinstance(event, Code_Event_Types.RemoveSourceViewEvent):
            self._remove_source_view(event)
        elif isinstance(event, Code_Event_Types.RemovedFileEvent):
            self._remove_file(event)
        elif isinstance(event, Code_Event_Types.RegisterCommandEvent):
            self._register_command(event)
        elif isinstance(event, Code_Event_Types.UnregisterCommandEvent):
            self._unregister_command(event)

        if not self.signal_mapper.active_view: return

        if isinstance(event, Code_Event_Types.GetActiveViewEvent):
            event.response = self.signal_mapper.active_view
        elif isinstance(event, Code_Event_Types.GetSourceViewsEvent):
            event.response = self
        elif isinstance(event, Code_Event_Types.TextChangedEvent):
            self.signal_mapper.active_view.command.exec("update_info_bar")
        elif isinstance(event, Code_Event_Types.SetActiveFileEvent):
            self.signal_mapper.set_buffer_to_active_view(event.buffer)

    def _register_command(self, event: Code_Event_Types.RegisterCommandEvent):
        if not isinstance(event.binding, list):
            event.binding = [ event.binding ]

        for binding in event.binding:
            self.state_manager.key_mapper.map_command(
                event.command_name,
                {
                    f"{event.binding_mode}": binding
                }
            )

        for view in self:
            view.command.add_command(
                event.command_name,
                event.command
            )

    def _unregister_command(self, event: Code_Event_Types.UnregisterCommandEvent):
        if not isinstance(event.binding, list):
            event.binding = [ event.binding ]

        for binding in event.binding:
            self.state_manager.key_mapper.unmap_command(
                event.command_name,
                {
                    f"{event.binding_mode}": binding
                }
            )

        for view in self:
            view.command.remove_command(
                event.command_name,
                event.command
            )

    def _get_command_system(self):
        event   = Event_Factory.create_event("create_command_system")
        self.message_to("commands", event)
        command = event.response

        del event
        return command

    def _remove_file(self, event: Code_Event_Types.RemovedFileEvent):
        for source_view in self:
            if not event.file.buffer == source_view.get_buffer(): continue
            if not event.next_file:
                if source_view.state in [SourceViewStates.INDEPENDENT, SourceViewStates.READONLY]: continue
                source_view.command.exec("new_file")
                self.state_manager.bind_marker_manager(source_view)
                continue

            source_view.set_buffer(event.next_file.buffer)
            self.state_manager.bind_marker_manager(source_view)

    def _remove_source_view(self, event: Code_Event_Types.RemovedFileEvent):
        event   = Event_Factory.create_event("removed_source_view", view = event.view)
        self.message(event)

        self.remove(event.view)
        self.signal_mapper.disconnect_signals(event.view)

    def create_source_view(self, state: SourceViewStates = SourceViewStates.INSERT):
        scrolled_win: Gtk.ScrolledWindow = Gtk.ScrolledWindow()
        source_view: SourceView          = SourceView(state)
        source_view.marker_manager       = MarkerManager()
        source_view.command              = self._get_command_system()
        self.state_manager.bind_marker_manager(source_view)

        scrolled_win.set_hexpand(True)
        scrolled_win.set_vexpand(True)

        source_view.command.set_data(source_view)
        self.signal_mapper.connect_signals(source_view)

        self.append(source_view)
        scrolled_win.add(source_view)
        scrolled_win.show_all()

        event = Event_Factory.create_event(
            "created_source_view", view = source_view
        )
        self.emit(event)

        return scrolled_win, source_view

    def first_map_load(self):
        for source_view in self:
            if source_view.state in [SourceViewStates.INDEPENDENT, SourceViewStates.READONLY]: continue
            source_view.command.exec("new_file")
            if not source_view.sibling_left: continue
            source_view.get_parent().hide()

        source_view = self[0]
        source_view.grab_focus()
        source_view.command.exec("load_start_files")
