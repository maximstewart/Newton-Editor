# Python imports

# Lib imports

# Application imports
from .operations import (
    EditCommit,
    EditEventRecord,
    EditOperation,
    EditPlan,
    EditTransactionException,
)



class TextEditCoordinator:
    """Applies validated edit plans to a GtkTextBuffer.

    The coordinator does not publish application events. Callers should go
    through ``EditingController.commit_plan`` (or another controller) so event
    publication, marker updates, and cursor policy live in one layer.
    """

    def __init__(self, buffer, file):
        self.buffer = buffer
        self.file   = file

    def create_plan(self) -> EditPlan:
        return EditPlan(
            revision = self.buffer.revision,
            length   = self.buffer.get_char_count()
        )

    def commit(
        self,
        plan: EditPlan,
        reason: str = "programmatic"
    ) -> EditCommit:
        operations = self._normalize_operations(plan)

        if plan.revision != self.buffer.revision:
            raise EditTransactionException(
                f"Stale edit plan: expected revision {plan.revision}, "
                f"buffer is at {self.buffer.revision}"
            )

        final_length   = plan.length + sum(op.delta for op in operations)
        cursor_offset  = self._validate_position(plan.cursor_offset, final_length)
        selection      = self._validate_selection(plan.selection, final_length)
        mark_positions = self._validate_mark_positions(
            plan.mark_positions, final_length
        )

        if not operations:
            self._apply_cursor_state(cursor_offset, selection, mark_positions)

            return EditCommit(
                revision       = self._current_edit_revision(),
                operations     = (),
                cursor_offset  = cursor_offset,
                selection      = selection,
                mark_positions = tuple(mark_positions),
                records        = (),
                modified_changed = False,
                reason         = reason,
                file           = self.file,
                buffer         = self.buffer
            )

        buffer        = self.buffer
        was_modified  = buffer.get_modified()
        records       = tuple(self._build_event_records(operations))
        applied       = []

        buffer.suspend_edit_signals()
        buffer.begin_user_action()

        try:
            with buffer.freeze_notify():
                for record in records:
                    self._apply_operation(record.operation)
                    applied.append(record)

                self._apply_cursor_state(
                    cursor_offset, selection, mark_positions
                )
        except Exception:
            self._rollback(applied)
            raise
        finally:
            buffer.end_user_action()
            buffer.resume_edit_signals()

        edit_revision = self._bump_edit_revision()

        return EditCommit(
            revision         = edit_revision,
            operations       = tuple(operation for operation in operations),
            cursor_offset    = cursor_offset,
            selection        = selection,
            mark_positions   = tuple(mark_positions),
            records          = records,
            modified_changed = buffer.get_modified() != was_modified,
            reason           = reason,
            file             = self.file,
            buffer           = buffer
        )

    def _current_edit_revision(self) -> int:
        if hasattr(self.buffer, "edit_revision"):
            return self.buffer.edit_revision

        return getattr(self.buffer, "revision", 0)

    def _bump_edit_revision(self) -> int:
        bump = getattr(self.buffer, "bump_edit_revision", None)
        if bump:
            return bump()

        revision = getattr(self.buffer, "revision", 0) + 1
        self.buffer.revision = revision
        return revision

    def _apply_cursor_state(
        self,
        cursor_offset: int | None,
        selection: tuple[int, int] | None,
        mark_positions: list[tuple[object, int]]
    ):
        if selection:
            start_itr = self.buffer.get_iter_at_offset(selection[0])
            end_itr   = self.buffer.get_iter_at_offset(selection[1])
            self.buffer.select_range(start_itr, end_itr)
        elif cursor_offset is not None:
            self.buffer.place_cursor(
                self.buffer.get_iter_at_offset(cursor_offset)
            )

        self._apply_mark_positions(mark_positions)

    def _normalize_operations(self, plan: EditPlan) -> list[EditOperation]:
        operations = []

        for operation in plan.operations:
            if operation.kind not in ("insert", "delete", "replace"):
                raise EditTransactionException(
                    f"Unknown edit operation kind: {operation.kind}"
                )

            if operation.kind == "insert":
                self._validate_range(operation.start, operation.start, plan.length)
                if not operation.text: continue
            elif operation.kind == "delete":
                self._validate_range(operation.start, operation.end, plan.length)
                if operation.start == operation.end: continue
            else:
                self._validate_range(operation.start, operation.end, plan.length)
                if operation.start == operation.end and not operation.text: continue

            operations.append(operation)

        operations = sorted(
            operations,
            key     = lambda operation: (operation.start, operation.end),
            reverse = True
        )

        previous_start = plan.length
        for operation in operations:
            if operation.end > previous_start:
                raise EditTransactionException(
                    f"Overlapping edit operations: {operation} overlaps a "
                    f"prior operation at offset {previous_start}"
                )

            previous_start = operation.start

        return operations

    def _validate_range(self, start: int, end: int, length: int):
        if start < 0 or end < start or end > length:
            raise EditTransactionException(
                f"Invalid edit range ({start}, {end}) for length {length}"
            )

    def _validate_position(self, offset: int | None, length: int) -> int | None:
        if offset is None: return None

        if offset < 0 or offset > length:
            raise EditTransactionException(
                f"Invalid cursor offset {offset} for length {length}"
            )

        return offset

    def _validate_selection(
        self, selection: tuple[int, int] | None, length: int
    ) -> tuple[int, int] | None:
        if not selection: return None

        start, end = selection
        self._validate_position(start, length)
        self._validate_position(end, length)

        return (start, end)

    def _validate_mark_positions(
        self,
        mark_positions: list[tuple[object, int]],
        length: int
    ) -> list[tuple[object, int]]:
        validated = []

        for mark, offset in mark_positions:
            if mark is None or mark.get_deleted():
                raise EditTransactionException(
                    "Cannot target a deleted or missing mark"
                )

            validated.append(
                (mark, self._validate_position(offset, length))
            )

        return validated

    def _apply_mark_positions(
        self,
        mark_positions: list[tuple[object, int]]
    ):
        for mark, offset in mark_positions:
            self.buffer.move_mark(
                mark, self.buffer.get_iter_at_offset(offset)
            )

    def _apply_operation(self, operation: EditOperation):
        buffer    = self.buffer
        start_itr = buffer.get_iter_at_offset(operation.start)

        if operation.kind == "insert":
            buffer.insert(start_itr, operation.text, -1)
            return

        end_itr = buffer.get_iter_at_offset(operation.end)

        if operation.kind == "delete":
            buffer.delete(start_itr, end_itr)
            return

        buffer.delete(start_itr, end_itr)
        buffer.insert(buffer.get_iter_at_offset(operation.start), operation.text, -1)

    def _rollback(self, applied: list[EditEventRecord]):
        for record in reversed(applied):
            self._revert_operation(record)

    def _revert_operation(self, record: EditEventRecord):
        operation = record.operation
        buffer    = self.buffer

        if operation.kind in ("insert", "replace") and operation.text:
            buffer.delete(
                buffer.get_iter_at_offset(operation.start),
                buffer.get_iter_at_offset(operation.start + len(operation.text))
            )

        if operation.kind in ("delete", "replace") and record.deleted_text:
            buffer.insert(
                buffer.get_iter_at_offset(operation.start),
                record.deleted_text,
                -1
            )

    def _build_event_records(
        self,
        operations: list[EditOperation]
    ) -> list[EditEventRecord]:
        records = []
        buffer  = self.buffer

        for operation in operations:
            start_itr  = buffer.get_iter_at_offset(operation.start)
            start_line = start_itr.get_line()
            start_col  = start_itr.get_line_offset()

            if operation.kind == "insert":
                end_line     = start_line
                end_col      = start_col
                deleted_text = ""
            else:
                end_itr      = buffer.get_iter_at_offset(operation.end)
                end_line     = end_itr.get_line()
                end_col      = end_itr.get_line_offset()
                deleted_text = buffer.get_text(start_itr, end_itr, True)

            records.append(
                EditEventRecord(
                    operation    = operation,
                    start_line   = start_line,
                    start_column = start_col,
                    end_line     = end_line,
                    end_column   = end_col,
                    deleted_text = deleted_text
                )
            )

        return records
