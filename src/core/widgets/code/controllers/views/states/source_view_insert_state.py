# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from libs.dto.states import SourceViewStates

from ....edit_intent import commit_text_input, get_printable_char

from .source_view_base_state import SourceViewsBaseState



class SourceViewsInsertState(SourceViewsBaseState):
    def __init__(self):
        super(SourceViewsInsertState, self).__init__()


    def _handle_text_input_intent(self, source_view, eve, key_mapper):
        text = get_printable_char(eve, key_mapper)
        if not text: return False

        commit_text_input(source_view.get_buffer(), text)
        return True
