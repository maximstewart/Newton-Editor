# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from libs.dto.states import SourceViewStates

from .source_view_base_state import SourceViewsBaseState



class SourceViewsCommandState(SourceViewsBaseState):
    def __init__(self):
        super(SourceViewsCommandState, self).__init__()


    def focus_in_event(self, source_view, event, emit):
        # Note: Keys are ignored here, so they should go to where commands are typed.
        source_view.command.exec("focus_command_line")
        return True

    def insert_text(self, file, text: str):
        return True

    def move_cursor(
        self,
        source_view,
        step: "Gtk.MovementStep",
        count: int,
        is_selection: bool,
        emit: callable
    ):
        return True

    def button_press_event(self, source_view, event):
        return True

    def button_release_event(self, source_view, event):
        return True

    def key_press_event(self, source_view, event, key_mapper):
        return True

    def key_release_event(self, source_view, event, key_mapper):
        return True
