# Python imports

# Lib imports

# Application imports
from core.widgets.code.edit_intent import commit_autopair



class Autopairs:
    def __init__(self):
        ...

    def handle_word_wrap(
        self, buffer, char_str: str, marker_manager = None
    ):
        wrap_block = self.get_wrap_block(char_str)
        if not wrap_block: return

        left_block, right_block = wrap_block
        commit_autopair(
            buffer, left_block, right_block, marker_manager
        )

        return True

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
