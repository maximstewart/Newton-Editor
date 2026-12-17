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


@dataclass(frozen = True)
class EditCommit:
    revision: int
    operations: tuple[EditOperation, ...]
    cursor_offset: int | None
    selection: tuple[int, int] | None



class TextEditCoordinator:
    def __init__(self, buffer, file):
        self.buffer = buffer
        self.file   = file

    def create_plan(self) -> EditPlan:
        return EditPlan(
            revision = self.buffer.revision,
            length   = self.buffer.get_char_count()
        )

    def commit(self, plan: EditPlan) -> EditCommit:
        operations = self._normalize_operations(plan)

        if plan.revision != self.buffer.revision:
            raise EditTransactionException(
                f"Stale edit plan: expected revision {plan.revision}, "
                f"buffer is at {self.buffer.revision}"
            )

        final_length  = plan.length + sum(op.delta for op in operations)
        cursor_offset = self._validate_position(plan.cursor_offset, final_length)
        selection     = self._validate_selection(plan.selection, final_length)

        if not operations:
            if selection:
                start_itr = self.buffer.get_iter_at_offset(selection[0])
                end_itr   = self.buffer.get_iter_at_offset(selection[1])
                self.buffer.select_range(start_itr, end_itr)
            elif cursor_offset is not None:
                self.buffer.place_cursor(
                    self.buffer.get_iter_at_offset(cursor_offset)
                )

            return EditCommit(
                revision      = self.buffer.revision,
                operations    = (),
                cursor_offset = cursor_offset,
                selection     = selection
            )

        logger.debug(
            f"Edit transaction start: file={self.file.fname} "
            f"revision={self.buffer.revision} operations={operations}"
        )

        buffer       = self.buffer
        was_modified = buffer.get_modified()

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
        finally:
            buffer.resume_edit_signals()
            buffer.end_user_action()

        commit = EditCommit(
            revision      = buffer.revision,
            operations    = tuple(operations),
            cursor_offset = cursor_offset,
            selection     = selection
        )

        self._emit_commit_events(commit, operations, was_modified)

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

    def _emit_commit_events(
        self,
        commit: EditCommit,
        operations: list[EditOperation],
        was_modified: bool
    ):
        if self.buffer.get_modified() != was_modified:
            event = Event_Factory.create_event(
                "modified_changed",
                file   = self.file,
                buffer = self.buffer
            )
            self.file.emit(event)

        event = Event_Factory.create_event(
            "text_changed",
            file   = self.file,
            buffer = self.buffer
        )
        self.file.emit(event)

        for operation in operations:
            self._emit_operation_event(operation, operations)

    def _emit_operation_event(
        self,
        operation: EditOperation,
        operations: list[EditOperation]
    ):
        if operation.kind in ("delete", "replace"):
            start_offset = self._final_offset(operation.start, operations)
            end_offset   = self._final_offset(operation.start, operations)

            if operation.kind == "delete":
                # Use the original span length clamped against the final buffer.
                max_offset   = self.buffer.get_char_count()
                end_offset   = min(start_offset + (operation.end - operation.start), max_offset)

            event = Event_Factory.create_event(
                "delete_range",
                file   = self.file,
                buffer = self.buffer,
                start  = self.buffer.get_iter_at_offset(start_offset),
                end    = self.buffer.get_iter_at_offset(end_offset)
            )
            self.file.emit(event)

        if operation.kind in ("insert", "replace") and operation.text:
            end_offset = \
                self._final_offset(operation.start, operations) + len(operation.text)
            end_offset = min(end_offset, self.buffer.get_char_count())

            event = Event_Factory.create_event(
                "text_inserted",
                file     = self.file,
                buffer   = self.buffer,
                location = self.buffer.get_iter_at_offset(end_offset),
                text     = operation.text,
                length   = len(operation.text)
            )
            self.file.emit(event)

    def _final_offset(
        self,
        offset: int,
        operations: list[EditOperation]
    ) -> int:
        return offset + sum(
            operation.delta
            for operation in operations
            if operation.start < offset
        )



def offset_for_line_col(text: str, line: int, col: int) -> int:
    lines = text.splitlines(keepends = True)
    if line < 0: line = 0

    if line >= len(lines):
        return len(text)

    offset    = sum(len(entry) for entry in lines[:line])
    line_text = lines[line].rstrip("\r\n")
    col       = max(0, min(col, len(line_text)))

    return offset + col
