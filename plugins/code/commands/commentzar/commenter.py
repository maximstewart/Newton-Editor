# Python imports

# Lib imports

# Application imports
from .mixins.code_comment_tags_mixin import CodeCommentTagsMixin



class Commenter(CodeCommentTagsMixin):
    def __init__(self):
        ...


    def keyboard_tggl_comment(self, buffer):
        language = buffer.get_language()
        if not language: return

        start_tag, end_tag = self.get_comment_tags(language)
        if not start_tag: return

        start_tag += " "
        end_tag    = end_tag or ""

        try:
            buffer.begin_user_action()

            if buffer.is_multi_insert:
                self._toggle_multi(buffer, start_tag, end_tag)
            else:
                line_range = self._get_line_range(
                    buffer,
                    buffer.get_insert(),
                    buffer.get_selection_bound(),
                    buffer.get_has_selection()
                )
                self._toggle_lines(buffer, [line_range], start_tag, end_tag)
        finally:
            buffer.end_user_action()

    def _toggle_multi(self, buffer, start_tag: str, end_tag: str):
        buffer.clear_insert_mark_highlights()

        line_ranges = [
            self._get_line_range(
                buffer, _mark.start, _mark.end, _mark.is_selection
            )
            for _mark in buffer.get_full_marks_collection()
        ]

        self._toggle_lines(buffer, line_ranges, start_tag, end_tag)

        # Uncommenting can collapse cursors onto the same position
        buffer.prune_overlapping_marks()

        for insert_mark in buffer.get_full_marks_collection():
            insert_mark.refresh_iters(buffer)
            insert_mark.highlight_region(buffer)

    def _get_line_range(
        self, buffer, start_mark, end_mark, is_selection: bool
    ) -> tuple:
        first = buffer.get_iter_at_mark(start_mark).get_line()
        if not is_selection:
            return first, first

        last = buffer.get_iter_at_mark(end_mark).get_line()

        return tuple( sorted((first, last)) )

    def _merge_line_ranges(self, line_ranges: list) -> list:
        merged = []

        for first, last in sorted(line_ranges):
            # Overlapping or touching ranges become one block
            if merged and first <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], last)
                continue

            merged.append([first, last])

        return merged

    def _toggle_lines(
        self, buffer, line_ranges: list, start_tag: str, end_tag: str
    ):
        targets = [] # (line, text, block indent)

        for first, last in self._merge_line_ranges(line_ranges):
            lines = [
                (line, self._get_line_text(buffer, line))
                for line in range(first, last + 1)
            ]
            base_indent = min(
                (self._indent_len(text) for _, text in lines if text.strip()),
                default = None
            )

            for line, text in lines:
                # Blank lines are skipped unless they are the whole block
                if not text.strip() and first != last: continue

                indent = base_indent
                if indent is None:
                    indent = len(text)

                targets.append((line, text, indent))

        # One decision for all cursors, so they never toggle against each other
        code         = [text for _, text, _ in targets if text.strip()]
        is_commented = bool(code) and all(
            text.lstrip().startswith(start_tag) for text in code
        )

        for line, text, indent in targets:
            if is_commented:
                self._uncomment_line(buffer, line, text, start_tag, end_tag)
                continue

            self._comment_line(buffer, line, indent, start_tag, end_tag)

    def _comment_line(
        self, buffer, line: int, indent: int, start_tag: str, end_tag: str
    ):
        if end_tag:
            itr = buffer.get_iter_at_line(line)
            if not itr.ends_line():
                itr.forward_to_line_end()

            # Keep cursors at the line end in front of the closing tag
            offset = itr.get_offset()
            marks  = itr.get_marks()

            buffer.insert(itr, end_tag)

            for mark in marks:
                buffer.move_mark(mark, buffer.get_iter_at_offset(offset))

        buffer.insert(buffer.get_iter_at_line_offset(line, indent), start_tag)

    def _uncomment_line(
        self, buffer, line: int, text: str, start_tag: str, end_tag: str
    ):
        if not text.lstrip().startswith(start_tag): return

        # Closing tag first, so that the opening tag's position stays valid
        end_col = text.rfind(end_tag) if end_tag else -1
        if end_col >= 0:
            self._delete_in_line(buffer, line, end_col, len(end_tag))

        self._delete_in_line(buffer, line, self._indent_len(text), len(start_tag))

    def _delete_in_line(self, buffer, line: int, column: int, length: int):
        start = buffer.get_iter_at_line_offset(line, column)
        end   = buffer.get_iter_at_line_offset(line, column + length)

        buffer.delete(start, end)

    def _get_line_text(self, buffer, line: int) -> str:
        start = buffer.get_iter_at_line(line)
        end   = start.copy()
        if not end.ends_line():
            end.forward_to_line_end()

        return buffer.get_text(start, end, True)

    def _indent_len(self, text: str) -> int:
        return len(text) - len(text.lstrip())
