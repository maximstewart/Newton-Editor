# Python imports

# Lib imports

# Application imports



class TelescopeMixin:

    def _setup_widget_signals(self):
        self.mode_bar.set_callback(self.show_mode)
        self.result_list.set_callbacks(self._on_select, self.activate_selected)
        self.search_entry.set_callback(self._on_query_changed)

    def _update_mode_bar(self):
        self.mode_bar.set_modes( self.get_modes() )
        if self._mode: self.mode_bar.select(self._mode.name)

    def _clear_search(self):
        if self._search: self._search.clear()

    def _on_query_changed(self):
        if not self.is_visible() or not self._mode: return
        self._search.on_query_changed()

    def _on_select(self, item: dict):
        if not item:
            self.preview.clear()
            return

        self.preview.show_item(item)

    def _on_hide(self, widget):
        self._clear_search()

    def _on_delete_event(self, widget, eve) -> bool:
        self.hide()
        return True

    def _on_focus_out_event(self, widget, eve):
        self.hide()

    def _on_parent_resize(self, parent, allocation):
        self._fit_to_parent()

    def _fit_to_parent(self):
        parent_x,     \
        parent_y      = self._parent.get_position()
        parent_width, \
        parent_height = self._parent.get_size()

        if parent_width == 0 or parent_height == 0: return

        width  = int(parent_width  * 0.75)
        height = int(parent_height * 0.75)

        self.resize(width, height)
        self.move(
            parent_x + (parent_width  - width)  // 2,
            parent_y + (parent_height - height) // 2
        )
