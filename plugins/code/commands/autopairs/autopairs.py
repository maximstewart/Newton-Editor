# Python imports

# Lib imports

# Application imports
from core.widgets.code.edit_coordinator import EditOperation



class Autopairs:
    def __init__(self):
        ...

    def handle_word_wrap(self, buffer, char_str: str):
        wrap_block = self.get_wrap_block(char_str)
        if not wrap_block: return

        selection = buffer.get_selection_bounds()
        if not selection:
            self.insert_pair(buffer, char_str, wrap_block)
            return True

        self.wrap_selection(buffer, char_str, wrap_block, selection)

        return True

    def insert_pair(
        self, buffer, char_str: str, wrap_block: tuple
    ):
        left_block, right_block = wrap_block
        insert_offset = \
            buffer.get_iter_at_mark( buffer.get_insert() ).get_offset()
        coordinator = buffer.edit_coordinator

        plan = coordinator.create_plan()
        plan.operations.append(
            EditOperation.insert(
                insert_offset, f"{left_block}{right_block}"
            )
        )
        plan.cursor_offset = insert_offset + len(left_block)
        coordinator.commit(plan)

    def wrap_selection(
        self, buffer, char_str: str, wrap_block: tuple, selection
    ):
        left_block, \
        right_block = wrap_block
        start_itr,  \
        end_itr     = selection
        start_offset = start_itr.get_offset()
        end_offset   = end_itr.get_offset()
        coordinator  = buffer.edit_coordinator

        plan = coordinator.create_plan()
        plan.operations.append(
            EditOperation.insert(start_offset, left_block)
        )
        plan.operations.append(
            EditOperation.insert(end_offset, right_block)
        )
        plan.selection = (
            start_offset + len(left_block),
            end_offset + len(left_block)
        )
        coordinator.commit(plan)

    def get_wrap_block(self, char_str) -> tuple:
        left_block  = ""
        right_block = ""

        match char_str:
            case "(" | ")":
                left_block  = "("
                right_block = ")"
            case "[" | "]":
                left_block  = "["
                right_block = "]"
            case "{" | "}":
                left_block  = "{"
                right_block = "}"
            case '"':
                left_block  = '"'
                right_block = '"'
            case "'":
                left_block  = "'"
                right_block = "'"
            case "`":
                left_block  = "`"
                right_block = "`"
            case _:
                return ()

        return left_block, right_block
