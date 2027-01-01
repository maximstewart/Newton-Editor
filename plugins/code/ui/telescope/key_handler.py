# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import Gtk

# Application imports



PAGE_STEP: int = 10
# Note: Opens and closes, whatever search is shown.
BINDING: str   = "<Control>b"



class KeyHandler:
    """ What the keys do while the Telescope window is open. """

    def __init__(self, telescope):
        super(KeyHandler, self).__init__()

        self.telescope = telescope


    def on_press(self, widget, eve) -> bool:
        pressed    = eve.state & Gtk.accelerator_get_default_mod_mask()
        is_control = pressed == Gdk.ModifierType.CONTROL_MASK

        match eve.keyval:
            case Gdk.KEY_Escape:
                self.telescope.hide()
            case Gdk.KEY_Return | Gdk.KEY_KP_Enter:
                self.telescope.activate_selected()
            case Gdk.KEY_Up:
                self.telescope.result_list.move(-1)
            case Gdk.KEY_Down:
                self.telescope.result_list.move(1)
            case Gdk.KEY_Page_Up:
                self.telescope.result_list.move(-PAGE_STEP)
            case Gdk.KEY_Page_Down:
                self.telescope.result_list.move(PAGE_STEP)
            case Gdk.KEY_Left if is_control:
                self.telescope.show_next_mode(-1)
            case Gdk.KEY_Right if is_control:
                self.telescope.show_next_mode(1)
            case Gdk.KEY_Tab | Gdk.KEY_ISO_Left_Tab:
                # Note: The focus stays on the query.
                ...
            case _:
                return False

        return True

    def on_release(self, widget, eve) -> bool:
        # Note: The editor opens us on release too, so closing on press would have
        #       it get the release and open us again.
        pressed = eve.state & Gtk.accelerator_get_default_mod_mask()
        if not pressed: return False

        if self._is_binding(BINDING, eve):
            self.telescope.hide()
            return True

        for mode in self.telescope.get_modes():
            if not self._is_binding(mode.binding, eve): continue

            if self.telescope.is_showing(mode.name):
                self.telescope.hide()
            else:
                self.telescope.show_mode(mode.name)

            return True

        return False

    def _is_binding(self, binding: str, eve) -> bool:
        keyval, modifiers = Gtk.accelerator_parse(binding)
        pressed           = eve.state & Gtk.accelerator_get_default_mod_mask()

        return Gdk.keyval_to_lower(eve.keyval) == keyval and pressed == modifiers
