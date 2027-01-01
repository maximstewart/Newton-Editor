# Python imports

# Lib imports

# Application imports



class OverlayMixin:
    """ Lets a dialog stay centered over, and sized to, its parent. """

    _parent                = None
    _size_allocate_id: int = None
    _show_id: int          = None


    def _on_delete_event(self, widget, eve) -> bool:
        # Note: Escape would otherwise destroy the dialog.
        self.hide()
        return True

    def _on_parent_resize(self, parent, allocation):
        self._fit_to_parent(parent)

    def _on_show(self, widget):
        # Note: The parent might not have been resized since we got it, or moved.
        self._fit_to_parent(self._parent)

    def _fit_to_parent(self, parent):
        parent_x,     \
        parent_y      = parent.get_position()
        parent_width, \
        parent_height = parent.get_size()

        if parent_width == 0 or parent_height == 0: return

        width  = int(parent_width  * 0.75)
        height = int(parent_height * 0.75)

        self.resize(width, height)
        self.move(
            parent_x + (parent_width  - width)  // 2,
            parent_y + (parent_height - height) // 2
        )

    def map_parent(self, parent):
        self._parent           = parent
        self._size_allocate_id = parent.connect("size-allocate", self._on_parent_resize)
        self._show_id          = self.connect("show", self._on_show)

        self.set_transient_for(parent)

    def unmap_parent(self):
        if not self._parent: return

        self._parent.disconnect(self._size_allocate_id)
        self.disconnect(self._show_id)
        self.set_transient_for(None)

        self._parent           = None
        self._size_allocate_id = None
        self._show_id          = None
