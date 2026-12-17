# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory



class ReplaceMixin:

    def _replace_word(
        self,
        current_index: int,
        to_text: str,
        buffer: any
    ):
        self.clear_highlight(buffer)

        start_itr, end_itr = self.matches[current_index]
        self.active_view.scroll_to_iter(end_itr, 0.2, False, 0, 0)

        event = Event_Factory.create_event(
            "edit_ranges",
            buffer = buffer,
            ranges = [ (
                start_itr.get_offset(),
                end_itr.get_offset(),
                to_text
            ) ],
            reason = "search_replace"
        )
        self._emit_edit(event)

    def _replace_all_words(self, to_text: str, buffer: any):
        ranges = [
            (
                start_itr.get_offset(),
                end_itr.get_offset(),
                to_text
            )
            for start_itr, end_itr in self.matches
        ]

        event = Event_Factory.create_event(
            "edit_ranges",
            buffer = buffer,
            ranges = ranges,
            reason = "search_replace_all"
        )
        self._emit_edit(event)

        self.find_entry.grab_focus()

    def _emit_edit(self, event):
        emit_to = getattr(self, "emit_to", None)
        if emit_to is None:
            raise RuntimeError("SearchReplace has no emit_to binding")

        emit_to("editing", event)
