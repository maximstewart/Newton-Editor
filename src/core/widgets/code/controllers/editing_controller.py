# Python imports

# Lib imports

# Application imports
from libs.controllers.controller_base import ControllerBase
from libs.event_factory import Event_Factory, Code_Event_Types

from core.editing.operations import (
    EditOperation,
    EditTransactionException,
    shift_for_operations,
)



class EditingController(ControllerBase):
    """Single entry point for buffer edits and edit event publication."""

    def __init__(self):
        if getattr(self, "_editing_controller_initialized", False):
            return

        super(EditingController, self).__init__()
        self._editing_controller_initialized = True


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, Code_Event_Types.TextInputEvent):
            buffer = self._event_buffer(event)
            event.response = self.handle_text_input(
                buffer,
                event.text,
                marker_manager = self._resolve_marker_manager(
                    buffer, event.mirror_markers
                ),
                reason         = event.reason
            )
        elif isinstance(event, Code_Event_Types.DeleteInputEvent):
            buffer = self._event_buffer(event)
            event.response = self.handle_delete_input(
                buffer,
                event.direction,
                marker_manager = self._resolve_marker_manager(
                    buffer, event.mirror_markers
                ),
                selection_only = event.selection_only,
                reason         = event.reason
            )
        elif isinstance(event, Code_Event_Types.NewlineInputEvent):
            buffer = self._event_buffer(event)
            event.response = self.handle_newline_input(
                buffer,
                marker_manager = self._resolve_marker_manager(
                    buffer, event.mirror_markers
                ),
                reason         = event.reason
            )
        elif isinstance(event, Code_Event_Types.CompletionAcceptedEvent):
            buffer = self._event_buffer(event)
            event.response = self.handle_completion_text(
                buffer,
                event.text,
                marker_manager = getattr(buffer, "marker_manager", None),
                reason         = event.reason
            )
        elif isinstance(event, Code_Event_Types.AutopairEvent):
            buffer = self._event_buffer(event)
            event.response = self.handle_autopair(
                buffer,
                event.left_block,
                event.right_block,
                marker_manager = getattr(buffer, "marker_manager", None),
                reason         = event.reason
            )
        elif isinstance(event, Code_Event_Types.EditRangesEvent):
            buffer = self._event_buffer(event)
            event.response = self.handle_edit_ranges(
                buffer,
                event.ranges,
                cursor_offset = event.cursor_offset,
                selection     = event.selection,
                reason        = event.reason
            )


    def _event_buffer(self, event):
        if event.buffer is not None:
            return event.buffer

        if event.view is not None:
            return event.view.get_buffer()

        return None

    def _resolve_marker_manager(self, buffer, mirror_markers: bool = True):
        if not mirror_markers or buffer is None:
            return None

        return getattr(buffer, "marker_manager", None)

    def _coordinator(self, buffer):
        coordinator = getattr(buffer, "edit_coordinator", None)
        if coordinator is None:
            raise EditTransactionException("Buffer has no edit coordinator")

        return coordinator


    def commit_plan(
        self,
        buffer,
        plan,
        reason: str = "programmatic",
        emit_text_changed: bool = True,
        marker_manager = None,
        collapse_keys = ()
    ):
        coordinator = self._coordinator(buffer)
        commit      = coordinator.commit(plan, reason = reason)

        if marker_manager is not None and collapse_keys:
            for key in collapse_keys:
                marker_manager.set_selection(key, False)

        if commit.operations:
            self._publish_commit(
                commit, emit_text_changed = emit_text_changed
            )

        return commit

    def _dispatch_event(self, event):
        if getattr(self, "controller_message_bus", None) is not None:
            self.emit(event)
            return

        file = event.file
        if file is not None:
            emit = getattr(file, "emit", None)
            if callable(emit):
                emit(event)

    def _publish_commit(self, commit, emit_text_changed: bool = True):
        file   = commit.file
        buffer = commit.buffer

        for record in commit.records:
            operation = record.operation

            if operation.kind in ("delete", "replace"):
                self._dispatch_event(
                    Event_Factory.create_event(
                        "delete_range",
                        file         = file,
                        buffer       = buffer,
                        revision     = commit.revision,
                        start_offset = operation.start,
                        end_offset   = operation.end,
                        start_line   = record.start_line,
                        start_column = record.start_column,
                        end_line     = record.end_line,
                        end_column   = record.end_column,
                        text         = record.deleted_text
                    )
                )

            if operation.kind in ("insert", "replace") and operation.text:
                self._dispatch_event(
                    Event_Factory.create_event(
                        "text_inserted",
                        file     = file,
                        buffer   = buffer,
                        revision = commit.revision,
                        offset   = operation.start,
                        line     = record.start_line,
                        column   = record.start_column,
                        text     = operation.text,
                        length   = len(operation.text)
                    )
                )

        if commit.modified_changed:
            self._dispatch_event(
                Event_Factory.create_event(
                    "modified_changed",
                    file   = file,
                    buffer = buffer
                )
            )

        operations = tuple(
            (operation.kind, operation.start, operation.end, operation.text)
            for operation in commit.operations
        )
        modified = bool(buffer.get_modified()) if buffer is not None else False
        self._dispatch_event(
            Event_Factory.create_event(
                "edit_committed",
                file             = file,
                buffer           = buffer,
                revision         = commit.revision,
                reason           = commit.reason,
                operations       = operations,
                cursor_offset    = commit.cursor_offset,
                selection        = commit.selection,
                modified         = modified,
                modified_changed = commit.modified_changed
            )
        )

        if emit_text_changed:
            self._dispatch_event(
                Event_Factory.create_event(
                    "text_changed",
                    file   = file,
                    buffer = buffer
                )
            )


    def handle_text_input(
        self,
        buffer,
        text: str,
        marker_manager = None,
        reason: str = "user_input"
    ):
        if buffer is None or not text: return None

        coordinator = self._coordinator(buffer)
        plan        = coordinator.create_plan()
        marker_runs = []
        collapse_keys = []

        if buffer.get_has_selection():
            start_itr, end_itr = buffer.get_selection_bounds()
            start_offset       = start_itr.get_offset()
            end_offset         = end_itr.get_offset()
            if start_offset > end_offset:
                start_offset, end_offset = end_offset, start_offset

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
            for marker in marker_manager.get_marker_ranges(buffer):
                if marker.is_selection:
                    plan.operations.append(
                        EditOperation.replace(marker.start, marker.end, text)
                    )
                    collapse_keys.append(marker.key)
                else:
                    plan.operations.append(
                        EditOperation.insert(marker.start, text)
                    )

                marker_runs.append(
                    (marker.start, marker.start_mark, marker.end_mark)
                )

        def mapped_target(origin: int) -> int:
            return origin + len(text) + shift_for_operations(
                plan.operations, origin
            )

        plan.cursor_offset = mapped_target(start_offset)

        for origin, start_mark, end_mark in marker_runs:
            cursor_offset = mapped_target(origin)
            plan.mark_positions.append((start_mark, cursor_offset))
            plan.mark_positions.append((end_mark, cursor_offset))

        return self.commit_plan(
            buffer, plan,
            reason         = reason,
            marker_manager = marker_manager,
            collapse_keys  = collapse_keys
        )

    def handle_delete_input(
        self,
        buffer,
        direction: str,
        marker_manager = None,
        selection_only: bool = False,
        reason: str = "user_input"
    ):
        if buffer is None: return None

        direction     = direction.upper()
        coordinator   = self._coordinator(buffer)
        plan          = coordinator.create_plan()
        raw_ranges    = []
        marker_runs   = []
        collapse_keys = []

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
            for marker in marker_manager.get_marker_ranges(buffer):
                marker_has_selection = marker.is_selection and marker.end > marker.start
                deletion_range, origin = deletion_for_cursor(
                    marker.start, marker.end, marker_has_selection
                )
                if deletion_range:
                    raw_ranges.append(deletion_range)

                marker_runs.append(
                    (origin, marker.start_mark, marker.end_mark)
                )
                collapse_keys.append(marker.key)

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

        return self.commit_plan(
            buffer, plan,
            reason         = reason,
            marker_manager = marker_manager,
            collapse_keys  = collapse_keys
        )

    def handle_newline_input(
        self,
        buffer,
        marker_manager = None,
        reason: str = "user_input"
    ):
        if buffer is None: return None

        coordinator   = self._coordinator(buffer)
        plan          = coordinator.create_plan()
        marker_runs   = []
        collapse_keys = []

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
            for marker in marker_manager.get_marker_ranges(buffer):
                marker_text = newline_text_at(marker.start)

                if marker.is_selection and marker.end > marker.start:
                    plan.operations.append(
                        EditOperation.replace(
                            marker.start, marker.end, marker_text
                        )
                    )
                else:
                    plan.operations.append(
                        EditOperation.insert(marker.start, marker_text)
                    )

                collapse_keys.append(marker.key)
                marker_runs.append(
                    (
                        marker.start, len(marker_text),
                        marker.start_mark, marker.end_mark
                    )
                )

        def mapped_target(origin: int, inserted_length: int) -> int:
            return origin + inserted_length + shift_for_operations(
                plan.operations, origin
            )

        plan.cursor_offset = mapped_target(
            leader_origin, leader_length
        )

        for origin, inserted_length, start_mark, end_mark in marker_runs:
            cursor_offset = mapped_target(origin, inserted_length)
            plan.mark_positions.append((start_mark, cursor_offset))
            plan.mark_positions.append((end_mark, cursor_offset))

        return self.commit_plan(
            buffer, plan,
            reason         = reason,
            marker_manager = marker_manager,
            collapse_keys  = collapse_keys
        )

    def handle_completion_text(
        self,
        buffer,
        text: str,
        marker_manager = None,
        reason: str = "completion"
    ):
        if buffer is None or not text: return None

        coordinator   = self._coordinator(buffer)
        plan          = coordinator.create_plan()
        marker_runs   = []
        collapse_keys = []

        def word_range_at(offset: int) -> tuple[int, int]:
            start_itr = buffer.get_iter_at_offset(offset)
            end_itr   = start_itr.copy()

            if not start_itr.starts_word():
                start_itr.backward_word_start()

            if not end_itr.ends_word() and not end_itr.ends_line():
                end_itr.forward_word_end()

            return start_itr.get_offset(), end_itr.get_offset()

        def append_operation(operation: EditOperation):
            if operation not in plan.operations:
                plan.operations.append(operation)

        leader_offset = \
            buffer.get_iter_at_mark( buffer.get_insert() ).get_offset()
        leader_start, leader_end = word_range_at(leader_offset)
        append_operation(
            EditOperation.replace(leader_start, leader_end, text)
        )

        if marker_manager:
            for marker in marker_manager.get_marker_ranges(buffer):
                start, end = word_range_at(marker.start)
                append_operation(
                    EditOperation.replace(start, end, text)
                )
                collapse_keys.append(marker.key)
                marker_runs.append(
                    (start, marker.start_mark, marker.end_mark)
                )

        def mapped_target(origin: int) -> int:
            return origin + len(text) + shift_for_operations(
                plan.operations, origin
            )

        plan.cursor_offset = mapped_target(leader_start)

        for origin, start_mark, end_mark in marker_runs:
            cursor_offset = mapped_target(origin)
            plan.mark_positions.append((start_mark, cursor_offset))
            plan.mark_positions.append((end_mark, cursor_offset))

        return self.commit_plan(
            buffer, plan,
            reason         = reason,
            marker_manager = marker_manager,
            collapse_keys  = collapse_keys
        )

    def mirror_native_insert(
        self,
        buffer,
        text: str,
        marker_manager = None
    ):
        if buffer is None or not text or marker_manager is None:
            return None

        if not marker_manager.buffer_markers:
            return None

        coordinator   = self._coordinator(buffer)
        plan          = coordinator.create_plan()
        marker_runs   = []
        collapse_keys = []

        for marker in marker_manager.get_marker_ranges(buffer):
            if marker.is_selection and marker.end > marker.start:
                plan.operations.append(
                    EditOperation.replace(marker.start, marker.end, text)
                )
            else:
                plan.operations.append(
                    EditOperation.insert(marker.start, text)
                )

            collapse_keys.append(marker.key)
            marker_runs.append(
                (marker.start, marker.start_mark, marker.end_mark)
            )

        def mapped_target(origin: int) -> int:
            return origin + len(text) + shift_for_operations(
                plan.operations, origin
            )

        for origin, start_mark, end_mark in marker_runs:
            cursor_offset = mapped_target(origin)
            plan.mark_positions.append((start_mark, cursor_offset))
            plan.mark_positions.append((end_mark, cursor_offset))

        return self.commit_plan(
            buffer, plan,
            reason            = "native_mirror",
            emit_text_changed = False,
            marker_manager    = marker_manager,
            collapse_keys     = collapse_keys
        )

    def handle_autopair(
        self,
        buffer,
        left_block: str,
        right_block: str,
        marker_manager = None,
        reason: str = "autopair"
    ):
        if buffer is None or not left_block or not right_block:
            return None

        coordinator    = self._coordinator(buffer)
        plan           = coordinator.create_plan()
        marker_targets = []
        collapse_keys  = []
        leader_wrap    = None
        leader_cursor  = None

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
            for marker in marker_manager.get_marker_ranges(buffer):
                if marker.is_selection and marker.end > marker.start:
                    plan.operations.append(
                        EditOperation.insert(marker.start, left_block)
                    )
                    plan.operations.append(
                        EditOperation.insert(marker.end, right_block)
                    )
                    marker_targets.append(
                        (
                            marker.start, marker.end,
                            marker.start_mark, marker.end_mark, True
                        )
                    )
                else:
                    if marker.is_selection:
                        collapse_keys.append(marker.key)

                    plan.operations.append(
                        EditOperation.insert(
                            marker.start, f"{left_block}{right_block}"
                        )
                    )
                    marker_targets.append(
                        (
                            marker.start, marker.start,
                            marker.start_mark, marker.end_mark, False
                        )
                    )

        def mapped_offset(origin: int) -> int:
            return origin + shift_for_operations(plan.operations, origin)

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

        return self.commit_plan(
            buffer, plan,
            reason         = reason,
            marker_manager = marker_manager,
            collapse_keys  = collapse_keys
        )

    def handle_edit_ranges(
        self,
        buffer,
        ranges: list,
        cursor_offset: int | None = None,
        selection: tuple | None = None,
        reason: str = "command"
    ):
        if buffer is None: return None

        coordinator = self._coordinator(buffer)
        plan        = coordinator.create_plan()

        for entry in ranges:
            if isinstance(entry, EditOperation):
                plan.operations.append(entry)
                continue

            start, end, text = entry
            if start == end:
                if text:
                    plan.operations.append(
                        EditOperation.insert(start, text)
                    )
            elif not text:
                plan.operations.append(
                    EditOperation.delete(start, end)
                )
            else:
                plan.operations.append(
                    EditOperation.replace(start, end, text)
                )

        plan.cursor_offset = cursor_offset
        plan.selection     = selection

        return self.commit_plan(buffer, plan, reason = reason)


    def publish_native_delete(
        self,
        file,
        buffer,
        start_offset: int,
        end_offset: int,
        start_line: int,
        start_column: int,
        end_line: int,
        end_column: int,
        deleted_text: str
    ):
        revision = self._bump_edit_revision(buffer)
        self._dispatch_event(
            Event_Factory.create_event(
                "delete_range",
                file         = file,
                buffer       = buffer,
                revision     = revision,
                start_offset = start_offset,
                end_offset   = end_offset,
                start_line   = start_line,
                start_column = start_column,
                end_line     = end_line,
                end_column   = end_column,
                text         = deleted_text
            )
        )

        modified = bool(buffer.get_modified()) if buffer is not None else False
        self._dispatch_event(
            Event_Factory.create_event(
                "edit_committed",
                file             = file,
                buffer           = buffer,
                revision         = revision,
                reason           = "native_delete",
                operations       = (
                    ("delete", start_offset, end_offset, ""),
                ),
                cursor_offset    = None,
                selection        = None,
                modified         = modified,
                modified_changed = False
            )
        )

    def publish_native_inserts(
        self,
        file,
        buffer,
        pending_records: list[dict],
        modified_changed: bool = False
    ):
        records = [
            record for record in pending_records
            if record.get("text")
        ]
        if not records:
            return

        revision = self._bump_edit_revision(buffer)

        for record in records:
            text = record["text"]
            self._dispatch_event(
                Event_Factory.create_event(
                    "text_inserted",
                    file     = file,
                    buffer   = buffer,
                    revision = revision,
                    offset   = record["offset"],
                    line     = record["line"],
                    column   = record["column"],
                    text     = text,
                    length   = len(text)
                )
            )

            if record.get("mirror", True):
                marker_manager = record.get("marker_manager")
                if marker_manager is None:
                    marker_manager = getattr(buffer, "marker_manager", None)

                if marker_manager:
                    self.mirror_native_insert(
                        buffer, text, marker_manager
                    )

        if modified_changed:
            self._dispatch_event(
                Event_Factory.create_event(
                    "modified_changed",
                    file   = file,
                    buffer = buffer
                )
            )

        operations = tuple(
            (
                "insert",
                record["offset"],
                record["offset"],
                record["text"]
            )
            for record in records
        )
        modified = bool(buffer.get_modified()) if buffer is not None else False
        self._dispatch_event(
            Event_Factory.create_event(
                "edit_committed",
                file             = file,
                buffer           = buffer,
                revision         = revision,
                reason           = "native_input",
                operations       = operations,
                cursor_offset    = None,
                selection        = None,
                modified         = modified,
                modified_changed = modified_changed
            )
        )
        self._dispatch_event(
            Event_Factory.create_event(
                "text_changed",
                file   = file,
                buffer = buffer
            )
        )

    def _bump_edit_revision(self, buffer) -> int:
        bump = getattr(buffer, "bump_edit_revision", None)
        if bump:
            return bump()

        revision = getattr(buffer, "revision", 0) + 1
        buffer.revision = revision
        return revision
