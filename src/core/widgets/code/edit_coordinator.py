# Compatibility re-exports. New code should import from core.editing.

from core.editing.coordinator import TextEditCoordinator
from core.editing.operations import (
    EditCommit,
    EditEventRecord,
    EditOperation,
    EditPlan,
    EditTransactionException,
    offset_for_line_col,
)
