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

            return getattr(self, method)(*args, **kwargs)
        except Exception as e:
            logger.error(e)
        finally:
            self.end_user_action()

    def get_wrapped_leader_mark(self) -> InsertMark:
        if not self.is_multi_insert: return

        leader_mark = getattr(self, "_leader_mark", None)

        if not leader_mark:
            leader_mark: InsertMark = InsertMark()
            self._leader_mark       = leader_mark

            leader_mark.set_is_leader(True)

        leader_mark.start        = self.get_insert()
        leader_mark.end          = self.get_selection_bound()
        leader_mark.is_selection = self.get_has_selection()

        return leader_mark

    def get_target_insert_iter(self, source_view: "SourceView", event) -> Gtk.TextIter:
        coords = source_view.window_to_buffer_coords(
            Gtk.TextWindowType.TEXT,
            event.x,
            event.y,
        )

        is_over_text, target_itr, _ = source_view.get_iter_at_position(
            coords.buffer_x,
            coords.buffer_y,
        )

        if not is_over_text:
            target_itr.forward_visible_line()
            target_itr.backward_char()

        return target_itr

    def get_full_marks_collection(self) -> list[InsertMark]:
        return [ self.get_wrapped_leader_mark() ] + self.insert_marks

    def get_sub_marks_collection(self) -> list[InsertMark]:
        return self.insert_marks

    def create_insert_mark_at_iter(self, target_iter: Gtk.TextIter) -> InsertMark:
        insert_mark: InsertMark = InsertMark()

        insert_mark.start.set_visible(True)

        self.add_mark(insert_mark.start, target_iter)
        self.add_mark(insert_mark.end, target_iter)
        self.insert_marks.append(insert_mark)

        return insert_mark

    def toggle_insert_mark_at_iter(self, target_iter: Gtk.TextIter):
        if self.remove_insert_mark_by_iter(target_iter):
            return

        self.create_insert_mark_at_iter(target_iter)

    def create_insert_mark_at_position(self, line: int, offset: int = 0) -> InsertMark:
        insert_mark: InsertMark   = InsertMark()
        target_iter: Gtk.TextIter = self.get_iter_at_line_offset(line, offset)

        insert_mark.start.set_visible(True)

        self.add_mark(insert_mark.start, target_iter)
        self.add_mark(insert_mark.end, target_iter)
        self.insert_marks.append(insert_mark)

        return insert_mark

    def remove_insert_mark(self, insert_mark: InsertMark):
        try:
            insert_mark.start.set_visible(False)
            self.delete_mark(insert_mark.start)
            self.delete_mark(insert_mark.end)
            self.insert_marks.remove(insert_mark)
        except Exception as e:
            logger.error(e)
            return False

        return True

    def remove_insert_mark_by_iter(self, target_iter: Gtk.TextIter) -> bool:
        marks = target_iter.get_marks()

        for insert_mark in self.insert_marks:
            if not insert_mark.start in marks: continue
            self.remove_insert_mark(insert_mark)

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

    def clear_insert_mark_highlights(self):
        tag_table     = self.get_tag_table()
        selection_tag = tag_table.lookup(self.insert_marker_highlight_key)

        start_iter, end_iter = self.get_bounds()
        self.remove_tag( selection_tag, start_iter, end_iter )

    # NOTE: Must be wrap called from 'buffer_action_as_user' method
    def insert_text_at_markers(self, char_str: str = ""):
        self.clear_insert_mark_highlights()

        for insert_mark in self.get_full_marks_collection():
            insert_mark.refresh_iters(self)

            if insert_mark.is_selection:
                self.delete(insert_mark.start_iter, insert_mark.end_iter)
                insert_mark.is_selection = False

            insert_mark.refresh_iters(self)
            self.insert(insert_mark.start_iter, char_str, -1)

    # NOTE: Must be wrap called from 'buffer_action_as_user' method
    def remove_text_at_markers(self, char_key: str = ""):
        self.clear_insert_mark_highlights()

        for insert_mark in self.get_full_marks_collection():
            insert_mark.refresh_iters(self)

            if insert_mark.is_selection:
                self.delete(insert_mark.start_iter, insert_mark.end_iter)
                insert_mark.is_selection = False

                continue

            insert_mark.refresh_iters(self)
            if char_key == "DELETE":
                insert_mark.start_iter.forward_char()

            self.backspace(insert_mark.start_iter, interactive = True, default_editable = True)

    # NOTE: Must be wrap called from 'buffer_action_as_user' method
    def cut_text_at_markers(self) -> str:
        self.clear_insert_mark_highlights()

        cut_txt_str = ""

        for insert_mark in self.get_full_marks_collection():
            if not insert_mark.is_selection: continue

            cut_txt_str += \
                "\n"    +  \
                self.get_text(
                    insert_mark.start_iter,
                    insert_mark.end_iter,
                    include_hidden_chars = True
                )

            self.delete(insert_mark.start_iter, insert_mark.end_iter)
            insert_mark.is_selection = False

        return cut_txt_str

    # NOTE: Must be wrap called from 'buffer_action_as_user' method
    def copy_text_at_markers(self) -> str:
        copy_txt_str = ""

        for insert_mark in self.get_full_marks_collection():
            if not insert_mark.is_selection: continue

            copy_txt_str += \
                "\n"     +  \
                self.get_text(
                    insert_mark.start_iter,
                    insert_mark.end_iter,
                    include_hidden_chars = True
                )

        return copy_txt_str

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

    def _move_marks_by_action(self, action: InsertMarkAction):
        self.clear_insert_mark_highlights()

        all_marks = self.get_full_marks_collection()
        marks     = all_marks[:1] if action.leader_only else all_marks

        for insert_mark in all_marks: # Note 'all_marks'
            insert_mark.refresh_iters(self)

        for insert_mark in marks:     # Note 'marks'
            self.pre_move_mark_by_action(insert_mark, action)

        if action.is_selection:
            self._block_overlapping_moves(marks, all_marks)

        for insert_mark in marks:
            insert_mark.commit_move_action_to_iters(action.keep_offset)

            self.move_mark(insert_mark.start, insert_mark.start_iter)
            self.move_mark(insert_mark.end, insert_mark.end_iter)

        if action.is_selection:
            for insert_mark in all_marks:
                insert_mark.highlight_region(self)

            return

        self.prune_overlapping_marks()

    def _block_overlapping_moves(self, marks: list, all_marks: list):
        """
            Cursor    Current    Wants
            A         0 -> 3    0 -> 4
            B         5 -> 3    5 -> 9 (head crosses the anchor)
            C         8 -> 10   8 -> 11

            A is checked against B's target (5–9). There is no overlap, so A passes.
            B is checked and runs into C, so it's blocked and goes back to covering 3–5.
            A's target (0–4) now overlaps B, but A was already checked.

            'while' loop only matters when a head crosses its anchor, as B's does in above example.
            Otherwise a target contains the current selection, so snapping back only shrinks it
            and one pass happens...
        """

        blocked_one = True

        while blocked_one:
            blocked_one = False

            for insert_mark in marks:
                if any(
                    insert_mark.intrudes_on(_mark)
                    for _mark in all_marks if _mark is not insert_mark
                ):
                    insert_mark.block_move()
                    blocked_one = True

    def pre_move_mark_by_action(
        self, insert_mark: InsertMark, action: InsertMarkAction
    ):
        insert_mark.is_selection = action.is_selection

        insert_mark.apply_move_action_to_iters(
            action.forward_action if action.is_forward else action.backward_action,
            action.keep_offset,
            action.is_selection
        )

    def prune_overlapping_marks(self):
        seen_offsets = set()

        for insert_mark in self.get_full_marks_collection():
            offset = self.get_iter_at_mark(insert_mark.start).get_offset()

            if insert_mark.is_leader or offset not in seen_offsets:
                seen_offsets.add(offset)
                continue

            self.remove_insert_mark(insert_mark)

        del seen_offsets
