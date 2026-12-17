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


def commit_delete_input(
    buffer,
    direction: str,
    marker_manager = None,
    selection_only: bool = False
):
    direction   = direction.upper()
    coordinator = buffer.edit_coordinator
    plan        = coordinator.create_plan()
    raw_ranges  = []
    marker_runs = []

    def deletion_for_cursor(
        start: int, end: int, has_selection: bool
    ) -> tuple[tuple[int, int] | None, int]:
        if has_selection and end > start:
            return (start, end), start

        if selection_only:
            return None, start

        if direction == "BACKSPACE":
            if start <= 0:
                return None, start

            itr = buffer.get_iter_at_offset(start).copy()
            if not itr.backward_cursor_position():
                return None, start

            previous = itr.get_offset()
            return (previous, start), previous

        length = buffer.get_char_count()
        if start >= length:
            return None, start

        itr = buffer.get_iter_at_offset(start).copy()
        if not itr.forward_cursor_position():
            return None, start

        return (start, itr.get_offset()), start

    if buffer.get_has_selection():
        start_itr, end_itr = buffer.get_selection_bounds()
        start = start_itr.get_offset()
        end   = end_itr.get_offset()

        if start > end:
            start, end = end, start

        has_selection = end > start
    else:
        start = buffer.get_iter_at_mark( buffer.get_insert() ).get_offset()
        end   = start
        has_selection = False

    deletion_range, leader_origin = deletion_for_cursor(
        start, end, has_selection
    )
    if deletion_range:
        raw_ranges.append(deletion_range)

    if marker_manager:
        for marker in marker_manager.buffer_markers.values():
            start_mark = marker["start_mark"]
            end_mark   = marker["end_mark"]
            start = buffer.get_iter_at_mark(start_mark).get_offset()
            end   = buffer.get_iter_at_mark(end_mark).get_offset()

            if start > end:
                start, end = end, start

            marker_has_selection = marker["is_selection"] and end > start
            deletion_range, origin = deletion_for_cursor(
                start, end, marker_has_selection
            )
            if deletion_range:
                raw_ranges.append(deletion_range)

            marker_runs.append((origin, start_mark, end_mark))
            marker["is_selection"] = False

    merged_ranges = []
    for start, end in sorted(raw_ranges):
        if start == end: continue

        if merged_ranges and start < merged_ranges[-1][1]:
            previous_start, previous_end = merged_ranges[-1]
            merged_ranges[-1] = (previous_start, max(previous_end, end))
        else:
            merged_ranges.append((start, end))

    for start, end in merged_ranges:
        plan.operations.append(
            EditOperation.delete(start, end)
        )

    def mapped_offset(origin: int) -> int:
        offset = origin

        for start, end in merged_ranges:
            if end <= origin:
                offset -= (end - start)
            elif start < origin < end:
                offset -= (origin - start)
                break

        return offset

    plan.cursor_offset = mapped_offset(leader_origin)

    for origin, start_mark, end_mark in marker_runs:
        cursor_offset = mapped_offset(origin)
        plan.mark_positions.append((start_mark, cursor_offset))
        plan.mark_positions.append((end_mark, cursor_offset))

    coordinator.commit(plan)


def commit_newline_input(buffer, marker_manager = None):
    coordinator = buffer.edit_coordinator
    plan        = coordinator.create_plan()
    marker_runs = []

    def newline_text_at(offset: int) -> str:
        itr        = buffer.get_iter_at_offset(offset)
        line_start = buffer.get_iter_at_line( itr.get_line() )
        prefix     = buffer.get_text(line_start, itr, True)

        indent = ""
        for char in prefix:
            if char not in (" ", "\t"):
                break
            indent += char

        return f"\n{indent}"

    if buffer.get_has_selection():
        start_itr, end_itr = buffer.get_selection_bounds()
        start = start_itr.get_offset()
        end   = end_itr.get_offset()

        if start > end:
            start, end = end, start

        text = newline_text_at(start)
        plan.operations.append(
            EditOperation.replace(start, end, text)
        )
        leader_origin = start
        leader_length = len(text)
    else:
        start = buffer.get_iter_at_mark( buffer.get_insert() ).get_offset()
        text  = newline_text_at(start)
        plan.operations.append(
            EditOperation.insert(start, text)
        )
        leader_origin = start
        leader_length = len(text)

    if marker_manager:
        for marker in marker_manager.buffer_markers.values():
            start_mark = marker["start_mark"]
            end_mark   = marker["end_mark"]
            start = buffer.get_iter_at_mark(start_mark).get_offset()
            end   = buffer.get_iter_at_mark(end_mark).get_offset()

            if start > end:
                start, end = end, start

            text = newline_text_at(start)

            if marker["is_selection"] and end > start:
                plan.operations.append(
                    EditOperation.replace(start, end, text)
                )
            else:
                plan.operations.append(
                    EditOperation.insert(start, text)
                )

            marker["is_selection"] = False
            marker_runs.append(
                (start, len(text), start_mark, end_mark)
            )

    def mapped_target(origin: int, inserted_length: int) -> int:
        shift = sum(
            operation.delta
            for operation in plan.operations
            if operation.start < origin
        )
        return origin + inserted_length + shift

    plan.cursor_offset = mapped_target(
        leader_origin, leader_length
    )

    for origin, inserted_length, start_mark, end_mark in marker_runs:
        cursor_offset = mapped_target(origin, inserted_length)
        plan.mark_positions.append((start_mark, cursor_offset))
        plan.mark_positions.append((end_mark, cursor_offset))

    coordinator.commit(plan)


def commit_completion_text(buffer, text: str, marker_manager = None):
    if not text: return

    coordinator = buffer.edit_coordinator
    plan        = coordinator.create_plan()
    marker_runs = []

    def word_range_at(offset: int) -> tuple[int, int]:
        start_itr = buffer.get_iter_at_offset(offset)
        end_itr   = start_itr.copy()

        if not start_itr.starts_word():
            start_itr.backward_word_start()

        if not end_itr.ends_word() and not end_itr.ends_line():
            end_itr.forward_word_end()

        return start_itr.get_offset(), end_itr.get_offset()

    leader_offset = \
        buffer.get_iter_at_mark( buffer.get_insert() ).get_offset()
    leader_start, leader_end = word_range_at(leader_offset)
    plan.operations.append(
        EditOperation.replace(leader_start, leader_end, text)
    )

    if marker_manager:
        for marker in marker_manager.buffer_markers.values():
            start_mark = marker["start_mark"]
            end_mark   = marker["end_mark"]
            offset = buffer.get_iter_at_mark(start_mark).get_offset()
            start, end = word_range_at(offset)

            plan.operations.append(
                EditOperation.replace(start, end, text)
            )
            marker["is_selection"] = False
            marker_runs.append((start, start_mark, end_mark))

    def mapped_target(origin: int) -> int:
        shift = sum(
            operation.delta
            for operation in plan.operations
            if operation.start < origin
        )
        return origin + len(text) + shift

    plan.cursor_offset = mapped_target(leader_start)

    for origin, start_mark, end_mark in marker_runs:
        cursor_offset = mapped_target(origin)
        plan.mark_positions.append((start_mark, cursor_offset))
        plan.mark_positions.append((end_mark, cursor_offset))

    coordinator.commit(plan)


def commit_native_insert_mirror(buffer, text: str, marker_manager):
    if not text or not marker_manager:
        return

    if not marker_manager.buffer_markers:
        return

    coordinator = buffer.edit_coordinator
    plan        = coordinator.create_plan()
    marker_runs = []

    for marker in marker_manager.buffer_markers.values():
        start_mark = marker["start_mark"]
        end_mark   = marker["end_mark"]
        start = buffer.get_iter_at_mark(start_mark).get_offset()
        end   = buffer.get_iter_at_mark(end_mark).get_offset()

        if start > end:
            start, end = end, start

        if marker["is_selection"] and end > start:
            plan.operations.append(
                EditOperation.replace(start, end, text)
            )
        else:
            plan.operations.append(
                EditOperation.insert(start, text)
            )

        marker["is_selection"] = False
        marker_runs.append((start, start_mark, end_mark))

    def mapped_target(origin: int) -> int:
        shift = sum(
            operation.delta
            for operation in plan.operations
            if operation.start < origin
        )
        return origin + len(text) + shift

    for origin, start_mark, end_mark in marker_runs:
        cursor_offset = mapped_target(origin)
        plan.mark_positions.append((start_mark, cursor_offset))
        plan.mark_positions.append((end_mark, cursor_offset))

    coordinator.commit(plan, emit_text_changed = False)


def commit_autopair(
    buffer,
    left_block: str,
    right_block: str,
    marker_manager = None
):
    coordinator   = buffer.edit_coordinator
    plan          = coordinator.create_plan()
    marker_targets = []
    leader_wrap   = None
    leader_cursor = None

    if buffer.get_has_selection():
        start_itr, end_itr = buffer.get_selection_bounds()
        start = start_itr.get_offset()
        end   = end_itr.get_offset()

        if start > end:
            start, end = end, start

        plan.operations.append(
            EditOperation.insert(start, left_block)
        )
        plan.operations.append(
            EditOperation.insert(end, right_block)
        )
        leader_wrap = (start, end)
    else:
        start = buffer.get_iter_at_mark( buffer.get_insert() ).get_offset()
        plan.operations.append(
            EditOperation.insert(
                start, f"{left_block}{right_block}"
            )
        )
        leader_cursor = start

    if marker_manager:
        for marker in marker_manager.buffer_markers.values():
            start_mark = marker["start_mark"]
            end_mark   = marker["end_mark"]
            start = buffer.get_iter_at_mark(start_mark).get_offset()
            end   = buffer.get_iter_at_mark(end_mark).get_offset()

            if start > end:
                start, end = end, start

            if marker["is_selection"] and end > start:
                plan.operations.append(
                    EditOperation.insert(start, left_block)
                )
                plan.operations.append(
                    EditOperation.insert(end, right_block)
                )
                marker_targets.append(
                    (start, end, start_mark, end_mark, True)
                )
            else:
                if marker["is_selection"]:
                    marker["is_selection"] = False

                plan.operations.append(
                    EditOperation.insert(
                        start, f"{left_block}{right_block}"
                    )
                )
                marker_targets.append(
                    (start, start, start_mark, end_mark, False)
                )

    def mapped_offset(origin: int) -> int:
        return origin + sum(
            operation.delta
            for operation in plan.operations
            if operation.start < origin
        )

    if leader_wrap:
        start, end = leader_wrap
        plan.selection = (
            mapped_offset(start) + len(left_block),
            mapped_offset(end)
        )
    else:
        plan.cursor_offset = \
            mapped_offset(leader_cursor) + len(left_block)

    for start, end, start_mark, end_mark, is_selection in marker_targets:
        if is_selection:
            inner_start = mapped_offset(start) + len(left_block)
            inner_end   = mapped_offset(end)
            plan.mark_positions.append((start_mark, inner_start))
            plan.mark_positions.append((end_mark, inner_end))
        else:
            cursor_offset = mapped_offset(start) + len(left_block)
            plan.mark_positions.append((start_mark, cursor_offset))
            plan.mark_positions.append((end_mark, cursor_offset))

    coordinator.commit(plan)
