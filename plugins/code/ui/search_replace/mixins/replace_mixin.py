# Python imports

# Lib imports

# Application imports
from core.widgets.code.edit_coordinator import EditOperation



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

        coordinator = buffer.edit_coordinator
        plan        = coordinator.create_plan()
        plan.operations.append(
            EditOperation.replace(
                start_itr.get_offset(), end_itr.get_offset(), to_text
            )
        )
        coordinator.commit(plan)

    def _replace_all_words(self, to_text: str, buffer: any):
        coordinator = buffer.edit_coordinator
        plan        = coordinator.create_plan()

        for start_itr, end_itr in self.matches:
            plan.operations.append(
                EditOperation.replace(
                    start_itr.get_offset(), end_itr.get_offset(), to_text
                )
            )

        coordinator.commit(plan)

        self.find_entry.grab_focus()
