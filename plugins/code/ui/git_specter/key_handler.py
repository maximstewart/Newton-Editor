# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import Gtk

# Application imports



PAGE_STEP: int = 10
BINDING: str   = "<Control><Shift>g"



class KeyHandler:
    """ What the keys do while the window is open. """

    def __init__(self, specter):
        super(KeyHandler, self).__init__()

        self.specter = specter


    def on_press(self, widget, eve) -> bool:
        pressed    = eve.state & Gtk.accelerator_get_default_mod_mask()
        is_control = pressed == Gdk.ModifierType.CONTROL_MASK
        # Note: Others are for the text, such as for selecting with Shift.
        if pressed and not is_control: return False

        match eve.keyval:
            case Gdk.KEY_Up if is_control:
                self.specter.diff_view.move_change(-1)
            case Gdk.KEY_Down if is_control:
                self.specter.diff_view.move_change(1)
            case Gdk.KEY_Left if is_control:
                self.specter.show_list(False)
            case Gdk.KEY_Right if is_control:
                self.specter.show_list(True)
            case _ if is_control:
                return False
            case Gdk.KEY_Escape:
                self.specter.hide()
            case Gdk.KEY_Up:
                self.specter.commit_list.move(-1)
            case Gdk.KEY_Down:
                self.specter.commit_list.move(1)
            case Gdk.KEY_Page_Up:
                self.specter.commit_list.move(-PAGE_STEP)
            case Gdk.KEY_Page_Down:
                self.specter.commit_list.move(PAGE_STEP)
            case _:
                return False

        return True

    def on_release(self, widget, eve) -> bool:
        # Note: The editor opens us on release too, so closing on press would have
        #       it get the release and open us again.
        keyval, modifiers = Gtk.accelerator_parse(BINDING)
        pressed           = eve.state & Gtk.accelerator_get_default_mod_mask()

        if not Gdk.keyval_to_lower(eve.keyval) == keyval or not pressed == modifiers: return False

        self.specter.hide()
        return True
