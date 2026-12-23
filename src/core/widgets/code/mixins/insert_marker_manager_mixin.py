# Python imports
from random import getrandbits
from dataclasses import dataclass, field

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

# Application imports



@dataclass
class InsertMark:
    mark_id: str        = field(default_factory = lambda: f"{getrandbits(128):032x}")
    is_selection: bool  = False
    left_gravity: bool  = False
    start: Gtk.TextMark = field(init = False)
    end: Gtk.TextMark   = field(init = False)

    def __post_init__(self):
        self.start = Gtk.TextMark.new(f"multi-insert-start-{self.mark_id}", self.left_gravity)
        self.end   = Gtk.TextMark.new(f"multi-insert-end-{self.mark_id}", self.left_gravity)



class InsertMarkerManagerMixin:

    def buffer_action_as_user(
        self,
        method: str,
        *args,
        **kwargs
    ):

        try:
            self.begin_user_action()

            getattr(self, method)(*args, **kwargs)
        except Exception as e:
            logger.error(e)
        finally:
            self.end_user_action()

    def get_wrapped_leader_mark(self, is_selection: bool = False) -> InsertMark:
        leader_mark: InsertMark  = InsertMark()

        leader_mark.start        = self.get_insert()
        leader_mark.end          = self.get_selection_bound()
        leader_mark.is_selection = is_selection

        return leader_mark

    def create_insert(self, target_iter: Gtk.TextIter) -> InsertMark:
        insert_mark: InsertMark = InsertMark()

        insert_mark.start.set_visible(True)

        self.add_mark(insert_mark.start, target_iter)
        self.add_mark(insert_mark.end, target_iter)
        self.insert_marks.append(insert_mark)

        return insert_mark

    def remove_insert(self, target_iter: Gtk.TextIter) -> bool:
        marks = target_iter.get_marks()

        for insert_mark in self.insert_marks:
            if not insert_mark.start in marks: continue

            insert_mark.start.set_visible(False)
            self.delete_mark(insert_mark.start)
            self.delete_mark(insert_mark.end)
            self.insert_marks.remove(insert_mark)

            return True

        return False

    def clear_insert_marks(self) -> bool:
        if not self.insert_marks: return False

        self.clear_insert_mark_highlights()
        for insert_mark in self.insert_marks:
            insert_mark.start.set_visible(False)
            self.delete_mark(insert_mark.start)
            self.delete_mark(insert_mark.end)

        self.insert_marks.clear()

        return True

    def highlight_insert_mark_region(
        self, start_iter: Gtk.TextIter, end_iter: Gtk.TextIter
    ):
        tag_table     = self.get_tag_table()
        selection_tag = tag_table.lookup("selection")

        if start_iter.compare(end_iter) <= 0:
            self.apply_tag(selection_tag, start_iter, end_iter)
        else:
            self.apply_tag(selection_tag, end_iter, start_iter)

    def clear_insert_mark_highlights(self):
        tag_table     = self.get_tag_table()
        selection_tag = tag_table.lookup("selection")

        start_iter, end_iter = self.get_bounds()
        self.remove_tag( selection_tag, start_iter, end_iter )

    # NOTE: Must be wrap called from 'buffer_action_as_user' method
    def insert_text_at_markers(self, char_str: str):
        marks = self.insert_marks + [ self.get_wrapped_leader_mark( self.get_has_selection() ) ]

        for insert_mark in marks:
            start_iter = self.get_iter_at_mark(insert_mark.start)
            end_iter   = self.get_iter_at_mark(insert_mark.end)

            if insert_mark.is_selection:
                self.clear_insert_mark_highlights()
                self.delete(start_iter, end_iter)
                insert_mark.is_selection = False

            start_iter = self.get_iter_at_mark(insert_mark.start)
            self.insert(start_iter, char_str, -1)

        del marks

    # NOTE: Must be wrap called from 'buffer_action_as_user' method
    def remove_text_at_markers(self, char_key: str):
        marks = self.insert_marks + [ self.get_wrapped_leader_mark( self.get_has_selection() ) ]

        for insert_mark in marks:
            start_iter = self.get_iter_at_mark(insert_mark.start)
            end_iter   = self.get_iter_at_mark(insert_mark.end)

            if insert_mark.is_selection:
                self.clear_insert_mark_highlights()
                self.delete(start_iter, end_iter)
                insert_mark.is_selection = False

                continue

            start_iter = self.get_iter_at_mark(insert_mark.start)

            if char_key == "DELETE":
                start_iter.forward_char()

            self.backspace(start_iter, interactive = True, default_editable = True)

        del marks

    def move_marks_by_char_logical_positions(
        self,
        is_forward:   bool,
        is_selection: bool,
        leader_only:  bool
    ):
        self._move_marks_by_action(
            is_forward,
            is_selection,
            leader_only,
            "forward_char",
            "backward_char"
        )

    def move_marks_by_char_visual_positions(
        self,
        is_forward:   bool,
        is_selection: bool,
        leader_only:  bool
    ):
        self.move_marks_by_char_logical_positions(
            is_forward,
            is_selection,
            leader_only
        )

    def move_marks_by_word(
        self,
        is_forward:   bool,
        is_selection: bool,
        leader_only:  bool
    ):
        self._move_marks_by_action(
            is_forward,
            is_selection,
            leader_only,
            "forward_word_end",
            "backward_word_start"
        )

    def move_marks_by_line(
        self,
        is_forward:   bool,
        is_selection: bool,
        leader_only:  bool
    ):
        self._move_marks_by_action(
            is_forward,
            is_selection,
            leader_only,
            "forward_line",
            "backward_line",
            keep_offset = True
        )

    def _move_marks_by_action(
        self,
        is_forward:      bool,
        is_selection:    bool,
        leader_only:     bool,
        forward_action:  str,
        backward_action: str,
        keep_offset:     bool = False,
    ):
        marks = [ self.get_wrapped_leader_mark(is_selection) ]
        if not leader_only:
            marks += self.insert_marks

        self.clear_insert_mark_highlights()
        for insert_mark in marks:
            self.move_mark_by_action(
                insert_mark,
                forward_action,
                backward_action,
                is_forward,
                is_selection,
                keep_offset
            )

        del marks

    def move_mark_by_action(
        self,
        insert_mark:     InsertMark,
        forward_action:  str,
        backward_action: str,
        is_forward:      bool,
        is_selection:    bool,
        keep_offset:     bool = False,
    ):
        start_iter = self.get_iter_at_mark(insert_mark.start)
        end_iter   = self.get_iter_at_mark(insert_mark.end)
        offset     = start_iter.get_line_offset()
        insert_mark.is_selection = is_selection

        getattr(start_iter, forward_action if is_forward else backward_action)()
        if keep_offset:
            start_iter.forward_chars(offset)

        if is_selection:
            self.move_mark(insert_mark.start, start_iter)
            self.highlight_insert_mark_region(start_iter, end_iter)

            return

        self.move_mark(insert_mark.start, start_iter)
        self.move_mark(insert_mark.end, start_iter)
