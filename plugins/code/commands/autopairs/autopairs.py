# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory



class Autopairs:
    def __init__(self):
        ...

    def handle_word_wrap(self, buffer, char_str: str, emit_to):
        wrap_block = self.get_wrap_block(char_str)
        if not wrap_block: return

        left_block, right_block = wrap_block
        event = Event_Factory.create_event(
            "autopair",
            buffer      = buffer,
            left_block  = left_block,
            right_block = right_block,
            reason      = "autopair"
        )
        emit_to("editing", event)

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
