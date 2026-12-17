# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from libs.dto.states import SourceViewStates

from ....edit_intent import (
    commit_delete_input, commit_newline_input, commit_text_input,
    get_printable_char
)

from .source_view_base_state import SourceViewsBaseState



class SourceViewsInsertState(SourceViewsBaseState):
    def __init__(self):
        super(SourceViewsInsertState, self).__init__()


    def _handle_editing_key_intent(self, source_view, eve, key_mapper):
        key = key_mapper.get_raw_keyname(eve).upper()

        if key in ("BACKSPACE", "DELETE"):
            commit_delete_input(source_view.get_buffer(), key)
            return True

        if key in ("RETURN", "KP_ENTER", "ENTER"):
            commit_newline_input(source_view.get_buffer())
            return True

        return False


    def _handle_text_input_intent(self, source_view, eve, key_mapper):
        text = get_printable_char(eve, key_mapper)
        if not text: return False

        commit_text_input(source_view.get_buffer(), text)
        return True
