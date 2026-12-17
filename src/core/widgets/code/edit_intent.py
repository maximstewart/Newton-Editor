# Python imports

# Lib imports
import gi
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk

# Application imports
from .edit_coordinator import EditOperation



def get_printable_char(eve, key_mapper) -> str | None:
    if key_mapper.is_control(eve) or key_mapper.is_super(eve):
        return None

    _, _, is_alt = key_mapper.get_modkeys_states(eve)
    if is_alt: return None

    unicode_value = Gdk.keyval_to_unicode(eve.keyval)
    if not unicode_value: return None

    char = chr(unicode_value)
    if not char.isprintable(): return None

    return char


def commit_text_input(buffer, text: str, marker_manager = None):
    coordinator = buffer.edit_coordinator
    plan        = coordinator.create_plan()
    marker_runs = []

    if buffer.get_has_selection():
        start_itr, end_itr = buffer.get_selection_bounds()
        start_offset       = start_itr.get_offset()
        end_offset         = end_itr.get_offset()
        plan.operations.append(
            EditOperation.replace(start_offset, end_offset, text)
        )
    else:
        start_offset = \
            buffer.get_iter_at_mark( buffer.get_insert() ).get_offset()
        plan.operations.append(
            EditOperation.insert(start_offset, text)
        )

    if marker_manager:
        for marker in marker_manager.buffer_markers.values():
            start_itr = buffer.get_iter_at_mark(marker["start_mark"])
            end_itr   = buffer.get_iter_at_mark(marker["end_mark"])
            start     = start_itr.get_offset()
            end       = end_itr.get_offset()

            if start > end:
                start, end = end, start

            if marker["is_selection"]:
                plan.operations.append(
                    EditOperation.replace(start, end, text)
                )
                marker["is_selection"] = False
            else:
                plan.operations.append(
                    EditOperation.insert(start, text)
                )

            marker_runs.append(
                (start, marker["start_mark"], marker["end_mark"])
            )

    def final_cursor_offset(origin: int) -> int:
        shift = sum(
            operation.delta
            for operation in plan.operations
            if operation.start < origin
        )
        return origin + len(text) + shift

    plan.cursor_offset = final_cursor_offset(start_offset)

    for origin, start_mark, end_mark in marker_runs:
        cursor_offset = final_cursor_offset(origin)
        plan.mark_positions.append((start_mark, cursor_offset))
        plan.mark_positions.append((end_mark, cursor_offset))

    coordinator.commit(plan)
