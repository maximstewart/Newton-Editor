# Python imports

# Lib imports
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

# Application imports
from libs.event_factory import Event_Factory
from libs.dto.states import CursorAction

from .input_utils import get_printable_char
from .source_view_base_state import SourceViewsBaseState



class SourceViewsMultiInsertState(SourceViewsBaseState):
    def __init__(self):
        super(SourceViewsMultiInsertState, self).__init__()

        self.cursor_action: CursorAction = None


    def move_cursor(
        self, source_view, step, count, is_selection,
        emit = None, ignore_leader: bool = False
    ):
        is_forward    = count > 0
        buffer        = source_view.get_buffer()
        marker_manager = buffer.marker_manager

        start_mark    = buffer.get_insert()
        end_mark      = buffer.get_selection_bound()
        start_itr     = buffer.get_iter_at_mark(start_mark)
        end_itr       = buffer.get_iter_at_mark(end_mark)
        has_selection = not start_itr.equal(end_itr)

        if not marker_manager:
            return True

        step_map      = {
            Gtk.MovementStep.LOGICAL_POSITIONS: ("char", marker_manager.move_by_char),
            Gtk.MovementStep.VISUAL_POSITIONS:  ("char", marker_manager.move_by_char),
            Gtk.MovementStep.WORDS:             ("word", marker_manager.move_by_word),
            Gtk.MovementStep.DISPLAY_LINES:     ("line", marker_manager.move_by_line),
        }

        kind, move_fn = step_map[step]
        move_fn(buffer, is_forward, is_selection)

        if ignore_leader: return True

        marker_manager._proc_move(
            buffer,
            is_forward,
            is_selection,
            kind,
            None,
            start_mark,
            end_mark,
            has_selection,
            start_itr,
            end_itr,
        )

        # self._signal_cursor_moved(source_view, emit)

        return True

    def key_press_event(self, source_view, event, key_mapper):
        char         = key_mapper.get_raw_keyname(event).upper()
        is_control   = key_mapper.is_control(event)
        is_shift     = key_mapper.is_shift(event)
        is_super     = key_mapper.is_super(event)
        marker_manager = source_view.get_buffer().marker_manager

        if char.upper() in ["BACKSPACE", "DELETE"]:
            self._emit_edit_intent(
                source_view,
                "delete_input",
                direction       = char.upper(),
                mirror_markers  = bool(marker_manager),
                reason          = "multi_input"
            )
            return True

        if char.upper() in ("RETURN", "KP_ENTER", "ENTER"):
            self._emit_edit_intent(
                source_view,
                "newline_input",
                mirror_markers = bool(marker_manager),
                reason         = "multi_input"
            )
            return True

        if self._do_cursor_moved(
            source_view, char, is_control, is_shift, is_super
        ):
            return True

        return super().key_press_event(source_view, event, key_mapper)

    def _handle_text_input_intent(self, source_view, eve, key_mapper):
        text = get_printable_char(eve, key_mapper)
        if not text: return False

        marker_manager = source_view.get_buffer().marker_manager
        self._emit_edit_intent(
            source_view,
            "text_input",
            text           = text,
            mirror_markers = bool(marker_manager),
            reason         = "multi_input"
        )
        return True

    def button_press_event(self, source_view, event):
        return True

    def button_release_event(self, source_view, event):
        buffer = source_view.get_buffer()
        if buffer.marker_manager:
            buffer.marker_manager.button_release_event(source_view, event)

    def _do_cursor_moved(
        self, source_view, char: str,
        is_control: bool, is_shift: bool, is_super: bool
    ):
        key = char.upper()
        if key not in {"LEFT", "RIGHT", "UP", "DOWN"}: return False

        direction = {
            "LEFT":  -1,
            "RIGHT":  1,
            "UP":    -1,
            "DOWN":   1,
        }[key]

        is_horizontal = key in {"LEFT", "RIGHT"}

        step  = \
            Gtk.MovementStep.VISUAL_POSITIONS if is_horizontal else Gtk.MovementStep.DISPLAY_LINES
        count = direction
        is_selection = is_shift

        if is_horizontal:
            if is_control:
                step = Gtk.MovementStep.WORDS
            if is_control and is_shift:
                is_selection = True
            if is_super:
                return self.move_cursor(
                    source_view,
                    step,
                    count,
                    is_selection  = False,
                    emit          = None,
                    ignore_leader = True,
                )
        else:
            if is_super:
                return self.move_cursor(
                    source_view,
                    step,
                    count,
                    is_selection,
                    emit          = None,
                    ignore_leader = True,
                )

        return self.move_cursor(
            source_view,
            step         = step,
            count        = count,
            is_selection = is_selection,
        )

    def _signal_cursor_moved(self, source_view, emit):
        buffer = source_view.get_buffer()
        itr    = buffer.get_iter_at_mark( buffer.get_insert() )
        line   = itr.get_line()
        char   = itr.get_line_offset()

        event  = Event_Factory.create_event(
            "cursor_moved",
            view   = source_view,
            buffer = buffer,
            line   = line,
            char   = char
        )

        emit(event)

