# Python imports

# Lib imports

# Application imports
from .input_utils import get_printable_char
from .source_view_base_state import SourceViewsBaseState



class SourceViewsInsertState(SourceViewsBaseState):
    def __init__(self):
        super(SourceViewsInsertState, self).__init__()


    def _handle_editing_key_intent(self, source_view, eve, key_mapper):
        key = key_mapper.get_raw_keyname(eve).upper()

        if key in ("BACKSPACE", "DELETE"):
            self._emit_edit_intent(
                source_view,
                "delete_input",
                direction       = key,
                mirror_markers  = False,
                reason          = "user_input"
            )
            return True

        if key in ("RETURN", "KP_ENTER", "ENTER"):
            self._emit_edit_intent(
                source_view,
                "newline_input",
                mirror_markers = False,
                reason         = "user_input"
            )
            return True

        return False


    def _handle_text_input_intent(self, source_view, eve, key_mapper):
        text = get_printable_char(eve, key_mapper)
        if not text: return False

        self._emit_edit_intent(
            source_view,
            "text_input",
            text           = text,
            mirror_markers = False,
            reason         = "user_input"
        )
        return True
