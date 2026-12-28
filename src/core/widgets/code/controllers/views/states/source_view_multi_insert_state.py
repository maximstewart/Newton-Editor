# Python imports

# Lib imports
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from libs.event_factory import Event_Factory
from libs.dto.states import CursorAction
from libs.dto.code.insert_mark_action import InsertMarkAction

from .source_view_base_state import SourceViewsBaseState



class SourceViewsMultiInsertState(SourceViewsBaseState):
    def __init__(self):
        super(SourceViewsMultiInsertState, self).__init__()

        self.cursor_action: CursorAction   = None


    def _do_modkey_actions(
        self, source_view, char_key: str, modkeys_states
    ) -> bool:
        is_control, \
        is_shift,   \
        is_alt       = modkeys_states

        if is_control:
            if self._do_cut_copy_paste(source_view, char_key):
                return True

        if is_shift:
            ...

        if is_alt:
            ...

        return False


    def _do_delete(
        self, source_view, char_key: str
    ) -> bool:
        if char_key not in {"BACKSPACE", "DELETE"}: return False

        buffer = source_view.get_buffer()
        buffer.buffer_action_as_user("remove_text_at_markers", char_key)

        return True

    def _do_cut_copy_paste(self, source_view, char_key: str) -> bool:
        clipboard = source_view.get_clipboard(Gdk.SELECTION_CLIPBOARD)
        buffer    = source_view.get_buffer()

        if char_key == "X":
            text = buffer.buffer_action_as_user("cut_text_at_markers")
            if text:
                clipboard.set_text(text, -1)

            return True

        if char_key == "C":
            text = buffer.buffer_action_as_user("copy_text_at_markers")
            if text:
                clipboard.set_text(text, -1)

            return True

        if char_key == "V":
            text = clipboard.wait_for_text()
            if text:
                buffer.buffer_action_as_user("insert_text_at_markers", text)

            return True

        return False

    def _do_cursor_moved(
        self, source_view, char_key: str, modkeys_states
    ) -> bool:
        if char_key not in {"LEFT", "RIGHT", "UP", "DOWN"}: return False

        is_control, \
        is_shift,   \
        is_alt,     \
        is_super      = modkeys_states
        is_horizontal = char_key in {"LEFT", "RIGHT"}
        is_selection  = is_shift
        leader_only   = is_super
        emit          = None,

        direction = {
            "LEFT":  -1,
            "RIGHT":  1,
            "UP":    -1,
            "DOWN":   1,
        }[char_key]

        step  = \
            Gtk.MovementStep.VISUAL_POSITIONS if is_horizontal else Gtk.MovementStep.DISPLAY_LINES
        if is_control:
            step = Gtk.MovementStep.WORDS

        count = direction

        return self.move_cursor(
            source_view,
            step,
            count,
            is_selection,
            emit,
            leader_only
        )

    def insert_text(self, file, text: str):
        return True

    def move_cursor(
        self,
        source_view,
        step: Gtk.MovementStep,
        count: int,
        is_selection: bool,
        emit: callable = None,
        leader_only: bool = False
    ):
        is_forward = count > 0
        buffer     = source_view.get_buffer()
        step_map   = {
            Gtk.MovementStep.LOGICAL_POSITIONS: ("char", buffer.move_marks_by_char_logical_positions),
            Gtk.MovementStep.VISUAL_POSITIONS:  ("char", buffer.move_marks_by_char_visual_positions),
            Gtk.MovementStep.WORDS:             ("word", buffer.move_marks_by_word),
            Gtk.MovementStep.DISPLAY_LINES:     ("line", buffer.move_marks_by_line)
        }

        kind, move_fn       = step_map[step]
        action              = InsertMarkAction()
        action.is_forward   = is_forward
        action.is_selection = is_selection
        action.leader_only  = leader_only

        move_fn(action)

        return True

    def button_press_event(self, source_view, event):
        return True

    def button_release_event(self, source_view, event):
        buffer      = source_view.get_buffer()
        target_iter = buffer.get_target_insert_iter(source_view, event)

        if buffer.remove_insert_mark_by_iter(target_iter):
            return

        buffer.create_insert_mark(target_iter)

    def key_press_event(self, source_view, event, key_mapper):
        buffer         = source_view.get_buffer()
        is_super       = key_mapper.is_super(event)
        is_future      = key_mapper._key_release_event(event)
        char_str       = key_mapper.get_char(event)
        char_key       = key_mapper.get_raw_keyname(event).upper()
        command        = key_mapper._key_press_event(event)
        modkeys_states = key_mapper.get_modkeys_states(event)

        if is_future:
            return True

        if command:
            response = source_view.command.exec_with_args(
                command, source_view, char_str, modkeys_states
            )

            return True if not response else response

        # NOTE: Override default 'move_cursor' event logic
        if self._do_cursor_moved(source_view, char_key, (*modkeys_states, is_super)):
            return True

        if self._do_delete(source_view, char_key):
            return True

        if self._do_modkey_actions(source_view, char_key, modkeys_states):
            return True

        if not char_str:
            return True

        buffer.buffer_action_as_user("insert_text_at_markers", char_str)
        return True
