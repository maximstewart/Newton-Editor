# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

# Application imports
from libs.dto.code.insert_mark import InsertMark
from libs.dto.code.insert_mark_action import InsertMarkAction



class InsertMarkerManagerMixin:

    def buffer_action_as_user(self, method: str, *args, **kwargs):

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

    def move_marks_by_char_logical_positions(self, action: InsertMarkAction):
        action.forward_action  = "forward_char"
        action.backward_action = "backward_char"

        self._move_marks_by_action(action)

    def move_marks_by_char_visual_positions(self, action: InsertMarkAction):
        self.move_marks_by_char_logical_positions(action)

    def move_marks_by_word(self, action: InsertMarkAction):
        action.forward_action  = "forward_word_end"
        action.backward_action = "backward_word_start"

        self._move_marks_by_action(action)

    def move_marks_by_line(self, action: InsertMarkAction):
        action.forward_action  = "forward_line"
        action.backward_action = "backward_line"
        action.keep_offset     = True

        self._move_marks_by_action(action)

    def get_full_marks_collection(self, is_selection: bool = False):
        return [ self.get_wrapped_leader_mark(is_selection) ] + self.insert_marks

    def get_sub_marks_collection(self):
        return self.insert_marks

    def _move_marks_by_action(self, action: InsertMarkAction):
        self.clear_insert_mark_highlights()

        for insert_mark in self.get_full_marks_collection( action.is_selection ):
            insert_mark.is_selection = action.is_selection
            insert_mark.refresh_iters(self)

            self.move_mark_by_action(insert_mark, action)

    def move_mark_by_action(
        self, insert_mark: InsertMark, action: InsertMarkAction
    ):
        insert_mark.apply_move_action_to_iters(
            action.forward_action if action.is_forward else action.backward_action,
            action.keep_offset,
            action.is_selection
        )

        if action.is_selection:
            self.move_mark_as_selection(insert_mark)
            return

        self.move_mark_as_unit(insert_mark)

    def move_mark_as_selection(self, insert_mark: InsertMark):
        self.move_mark_as_unit(insert_mark)

        self.highlight_insert_mark_region(
            insert_mark.start_iter, insert_mark.end_iter
        )

    def move_mark_as_unit(self, insert_mark: InsertMark):
        self.move_mark(insert_mark.start, insert_mark.start_iter)
        self.move_mark(insert_mark.end, insert_mark.end_iter)
