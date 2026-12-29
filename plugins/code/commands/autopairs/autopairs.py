# Python imports

# Lib imports

# Application imports



class Autopairs:
    def __init__(self):
        ...

    def handle_word_wrap(self, buffer, char_str: str) -> bool:
        wrap_block = self.get_wrap_block(char_str)
        if not wrap_block: return False

        self.wrap(buffer, wrap_block)

        return True

    def wrap(self, buffer, wrap_block: tuple):
        try:
            buffer.begin_user_action()

            if buffer.is_multi_insert:
                self._wrap_multi(buffer, wrap_block)
            else:
                self._wrap_between(
                    buffer,
                    buffer.get_insert(),
                    buffer.get_selection_bound(),
                    buffer.get_has_selection(),
                    wrap_block
                )
        finally:
            buffer.end_user_action()

    def _wrap_multi(self, buffer, wrap_block: tuple):
        buffer.clear_insert_mark_highlights()

        # Document order, not leader first, so that touching
        # selections don't swallow each other's brackets.
        insert_marks = sorted(
            buffer.get_full_marks_collection(),
            key = lambda _mark: min(
                self._get_offsets(buffer, _mark.start, _mark.end)
            )
        )

        for insert_mark in insert_marks:
            self._wrap_between(
                buffer,
                insert_mark.start,
                insert_mark.end,
                insert_mark.is_selection,
                wrap_block
            )

        for insert_mark in insert_marks:
            insert_mark.refresh_iters(buffer)
            insert_mark.highlight_region(buffer)

    def _wrap_between(
        self, buffer, start_mark, end_mark, is_selection: bool, wrap_block: tuple
    ):
        left_block, right_block = wrap_block
        start, end = sorted( self._get_offsets(buffer, start_mark, end_mark) )
        if not is_selection:
            end = start

        buffer.insert(buffer.get_iter_at_offset(end), right_block)
        buffer.insert(buffer.get_iter_at_offset(start), left_block)

        # Cursor ends up inside the pair; a selection stays on the inner text
        shift = len(left_block)
        buffer.move_mark(start_mark, buffer.get_iter_at_offset(start + shift))
        buffer.move_mark(end_mark, buffer.get_iter_at_offset(end + shift))

    def _get_offsets(self, buffer, start_mark, end_mark) -> tuple:
        return (
            buffer.get_iter_at_mark(start_mark).get_offset(),
            buffer.get_iter_at_mark(end_mark).get_offset()
        )

    def get_wrap_block(self, char_str) -> tuple:
        match char_str:
            case "(" | ")":
                return "(", ")"
            case "[" | "]":
                return "[", "]"
            case "{" | "}":
                return "{", "}"
            case '"' | "'" | "`":
                return char_str, char_str
            case _:
                return ()
