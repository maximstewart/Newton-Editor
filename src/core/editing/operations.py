# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from libs.text_utils import offset_for_line_col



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
class EditEventRecord:
    operation: EditOperation
    start_line: int
    start_column: int
    end_line: int
    end_column: int
    deleted_text: str


@dataclass(frozen = True)
class EditCommit:
    revision: int
    operations: tuple[EditOperation, ...] = ()
    cursor_offset: int | None             = None
    selection: tuple[int, int] | None     = None
    mark_positions: tuple[tuple[object, int], ...] = ()
    records: tuple[EditEventRecord, ...]  = ()
    modified_changed: bool                = False
    reason: str                           = "programmatic"
    file: object                          = None
    buffer: object                        = None


def shift_for_operations(
    operations: list[EditOperation] | tuple[EditOperation, ...],
    origin: int
) -> int:
    """Delta applied at an offset by operations starting strictly before it."""
    return sum(
        operation.delta
        for operation in operations
        if operation.start < origin
    )
