# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types



class EditTransactionException(Exception):
    ...



@dataclass(frozen = True)
class EditOperation:
    kind: str
    start: int
    end: int  = 0
    text: str = ""

    @classmethod
    def insert(cls, offset: int, text: str) -> "EditOperation":
        return cls(kind = "insert", start = offset, end = offset, text = text)

    @classmethod
    def delete(cls, start: int, end: int) -> "EditOperation":
        return cls(kind = "delete", start = start, end = end)

    @classmethod
    def replace(cls, start: int, end: int, text: str) -> "EditOperation":
        return cls(kind = "replace", start = start, end = end, text = text)

    @property
    def delta(self) -> int:
        if self.kind == "insert":
            return len(self.text)
        if self.kind == "delete":
            return -(self.end - self.start)
        return len(self.text) - (self.end - self.start)


@dataclass
class EditPlan:
    revision: int
    length: int
    operations: list[EditOperation] = field(default_factory = list)
    cursor_offset: int | None       = None
    selection: tuple[int, int] | None = None
    mark_positions: list[tuple[object, int]] = field(default_factory = list)


@dataclass(frozen = True)
class EditCommit:
    revision: int
    operations: tuple[EditOperation, ...]
    cursor_offset: int | None
    selection: tuple[int, int] | None
    mark_positions: tuple[tuple[object, int], ...] = ()


@dataclass(frozen = True)
class _EditEventRecord:
    operation: EditOperation
    start_line: int
    start_column: int
    end_line: int
    end_column: int
    deleted_text: str



class TextEditCoordinator:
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
        emit_text_changed: bool = True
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
            if selection:
                start_itr = self.buffer.get_iter_at_offset(selection[0])
                end_itr   = self.buffer.get_iter_at_offset(selection[1])
                self.buffer.select_range(start_itr, end_itr)
            elif cursor_offset is not None:
                self.buffer.place_cursor(
                    self.buffer.get_iter_at_offset(cursor_offset)
                )

            self._apply_mark_positions(mark_positions)

            return EditCommit(
                revision       = self.buffer.revision,
                operations     = (),
                cursor_offset  = cursor_offset,
                selection      = selection,
                mark_positions = tuple(mark_positions)
            )

        logger.debug(
            f"Edit transaction start: file={self.file.fname} "
            f"revision={self.buffer.revision} operations={operations}"
        )

        buffer         = self.buffer
        was_modified   = buffer.get_modified()
        event_records  = self._build_event_records(operations)

        buffer.begin_user_action()
        buffer.suspend_edit_signals()

        try:
            with buffer.freeze_notify():
                for operation in operations:
                    self._apply_operation(operation)

                if selection:
                    start_itr = buffer.get_iter_at_offset(selection[0])
                    end_itr   = buffer.get_iter_at_offset(selection[1])
                    buffer.select_range(start_itr, end_itr)
                elif cursor_offset is not None:
                    buffer.place_cursor( buffer.get_iter_at_offset(cursor_offset) )

                self._apply_mark_positions(mark_positions)
        finally:
            buffer.resume_edit_signals()
            buffer.end_user_action()

        commit = EditCommit(
            revision       = buffer.revision,
            operations     = tuple(operations),
            cursor_offset  = cursor_offset,
            selection      = selection,
            mark_positions = tuple(mark_positions)
        )

        self._emit_commit_events(
            commit, event_records, was_modified, emit_text_changed
        )

        logger.debug(
            f"Edit transaction commit: file={self.file.fname} "
            f"revision={commit.revision} applied={len(operations)}"
        )

        return commit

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

    def _build_event_records(
        self,
        operations: list[EditOperation]
    ) -> list[_EditEventRecord]:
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
                _EditEventRecord(
                    operation    = operation,
                    start_line   = start_line,
                    start_column = start_col,
                    end_line     = end_line,
                    end_column   = end_col,
                    deleted_text = deleted_text
                )
            )

        return records

    def _emit_commit_events(
        self,
        commit: EditCommit,
        event_records: list[_EditEventRecord],
        was_modified: bool,
        emit_text_changed: bool = True
    ):
        if self.buffer.get_modified() != was_modified:
            event = Event_Factory.create_event(
                "modified_changed",
                file   = self.file,
                buffer = self.buffer
            )
            self.file.emit(event)

        if emit_text_changed:
            event = Event_Factory.create_event(
                "text_changed",
                file   = self.file,
                buffer = self.buffer
            )
            self.file.emit(event)

        for record in event_records:
            self._emit_operation_event(commit, record)

    def _emit_operation_event(
        self,
        commit: EditCommit,
        record: _EditEventRecord
    ):
        operation = record.operation

        if operation.kind in ("delete", "replace"):
            event = Event_Factory.create_event(
                "delete_range",
                file         = self.file,
                buffer       = self.buffer,
                revision     = commit.revision,
                start_offset = operation.start,
                end_offset   = operation.end,
                start_line   = record.start_line,
                start_column = record.start_column,
                end_line     = record.end_line,
                end_column   = record.end_column,
                text         = record.deleted_text
            )
            self.file.emit(event)

        if operation.kind in ("insert", "replace") and operation.text:
            event = Event_Factory.create_event(
                "text_inserted",
                file             = self.file,
                buffer           = self.buffer,
                revision         = commit.revision,
                offset           = operation.start,
                line             = record.start_line,
                column           = record.start_column,
                text             = operation.text,
                length           = len(operation.text),
                from_transaction = True
            )
            self.file.emit(event)



def offset_for_line_col(text: str, line: int, col: int) -> int:
    lines = text.splitlines(keepends = True)
    if line < 0: line = 0

    if line >= len(lines):
        return len(text)

    offset    = sum(len(entry) for entry in lines[:line])
    line_text = lines[line].rstrip("\r\n")
    col       = max(0, min(col, len(line_text)))

    return offset + col
