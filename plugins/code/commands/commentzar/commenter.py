# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory
from libs.text_utils import offset_for_line_col

from .mixins.code_comment_tags_mixin import CodeCommentTagsMixin



class Commenter(CodeCommentTagsMixin):
    def __init__(self):
        ...


    def keyboard_tggl_comment(self, buffer, emit_to):
        language = buffer.get_language()
        if not language: return

        start_tag, end_tag = self.get_comment_tags(language)
        if not (start_tag or end_tag): return

        start_tag += " "
        end_tag    = end_tag or ""
        bounds     = buffer.get_selection_bounds()

        (self._bounds_comment if bounds else self._line_comment)(
            buffer, start_tag, end_tag, bounds, emit_to
        )

    def _line_comment(
        self, buffer, start_tag: str, end_tag: str, bounds, emit_to
    ):
        start = buffer.get_iter_at_mark(buffer.get_insert()).copy()
        end   = start.copy()
        line, col = start.get_line() + 1, start.get_line_offset()

        if not start.starts_line():
            start.set_line_offset(0)
        if not end.ends_line():
            end.forward_to_line_end()

        text     = buffer.get_text(start, end, True)
        stripped = text.lstrip()
        indent   = text[:-len(stripped)] if stripped else text

        if stripped.startswith(start_tag):
            stripped = stripped[len(start_tag):].lstrip().replace(end_tag, "", 1)
        else:
            stripped = f"{start_tag}{stripped}{end_tag}"

        new_text     = indent + stripped
        start_offset = start.get_offset()
        end_offset   = end.get_offset()
        full_text    = buffer.get_text(
            buffer.get_start_iter(), buffer.get_end_iter(), True
        )
        final_text   = \
            full_text[:start_offset] + new_text + full_text[end_offset:]

        event = Event_Factory.create_event(
            "edit_ranges",
            buffer        = buffer,
            ranges        = [ (start_offset, end_offset, new_text) ],
            cursor_offset = offset_for_line_col(final_text, line, col),
            reason        = "comment"
        )
        emit_to("editing", event)

    def _bounds_comment(
        self, buffer, start_tag: str, end_tag: str, bounds, emit_to
    ):
        def indent_len(s): return len(s) - len(s.lstrip())

        def insert(line, idx):
            return f"{line[:idx]}{start_tag}{line[idx:]}{end_tag}"

        def process(lines):
            base_indent = min(
                (indent_len(l) for l in lines if l.strip()),
                default = 0
            )

            is_commented = all(
                l.lstrip().startswith(start_tag)
                for l in lines if l.strip()
            )

            if is_commented:
                return [
                    l.replace(start_tag, "", 1).replace(end_tag, "", 1)
                    if l.lstrip().startswith(start_tag.lstrip())
                    else l
                    for l in lines
                ]

            return [
                l if not l.strip()
                else insert(l, base_indent)
                for l in lines
            ]

        start, end  = bounds
        sline, scol = start.get_line(), start.get_line_offset()
        eline, ecol = end.get_line(), end.get_line_offset()

        if not start.starts_line():
            start.set_line_offset(0)
        if not end.ends_line():
            end.forward_to_line_end()

        lines        = buffer.get_text(start, end, True).splitlines()
        new_text     = "\n".join(process(lines))
        start_offset = start.get_offset()
        end_offset   = end.get_offset()
        full_text    = buffer.get_text(
            buffer.get_start_iter(), buffer.get_end_iter(), True
        )
        final_text   = \
            full_text[:start_offset] + new_text + full_text[end_offset:]

        event = Event_Factory.create_event(
            "edit_ranges",
            buffer    = buffer,
            ranges    = [ (start_offset, end_offset, new_text) ],
            selection = (
                offset_for_line_col(final_text, sline, scol),
                offset_for_line_col(final_text, eline, ecol)
            ),
            reason    = "comment"
        )
        emit_to("editing", event)
