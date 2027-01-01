# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from .completion_popup import CompletionPopup
from .output_list import OutputList



BINDING: str       = "<Control>i"
OUTPUT_HEIGHT: int = 220



class CommandPanel(Gtk.Box):
    """
        The line that commands are typed in, and their output above it.
        Up and Down go through earlier commands. Tab switches between the line and
        the output. Escape cancels what's going on, or closes. While the popup is open,
        these are for picking in it, and for closing it.
    """

    def __init__(self):
        super(CommandPanel, self).__init__()

        self._on_run: callable    = None
        self._on_cancel: callable = None
        self._on_close: callable  = None
        self._complete: callable  = None

        # Note: Gets the keys while something is asked.
        self._on_key: callable    = None

        self._history: list[str]  = []
        self._index: int          = 0
        self._draft: str          = ""
        self._is_typed: bool      = True

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.get_style_context().add_class("command-mode-panel")
        self.set_orientation(Gtk.Orientation.VERTICAL)
        self.set_hexpand(True)

    def _setup_signals(self):
        self.connect("key-release-event", self._on_key_release)
        self.connect("destroy", lambda widget: self.popup.destroy())

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        line            = Gtk.Box(spacing = 4)
        self.output     = OutputList()
        self.prompt_lbl = Gtk.Label(xalign = 0)
        self.entry      = Gtk.Entry()
        self.popup      = CompletionPopup()

        self.output.set_size_request(-1, OUTPUT_HEIGHT)
        self.prompt_lbl.set_margin_start(4)
        self.prompt_lbl.set_line_wrap(True)
        line.set_margin_start(4)
        self.popup.set_relative_to(self.entry)

        line.pack_start( Gtk.Label(label = ":"), False, False, 0 )
        line.pack_start(self.entry, True, True, 0)

        self.add(self.output)
        self.add(self.prompt_lbl)
        self.add(line)

        self._setup_widget_signals()

        line.show_all()
        self.output.tree_view.show()

    def _setup_widget_signals(self):
        self.popup.set_callback(self._take)
        self.entry.connect("changed", self._on_changed)
        self.entry.connect("focus-out-event", lambda widget, eve: self.popup.close())
        self.entry.connect("activate", self._on_activate)
        # Note: These use some of the keys too, and get them before us.
        self.entry.connect("key-press-event", self._on_key_press)
        self.output.tree_view.connect("key-press-event", self._on_key_press)

    def _on_activate(self, entry):
        text = entry.get_text()
        self.set_text("")

        if text.strip(): self._remember(text)
        self._on_run(text)

    def _on_key_press(self, widget, eve) -> bool:
        is_line = widget is self.entry
        pressed = eve.state & Gtk.accelerator_get_default_mod_mask()
        if is_line and self.popup.is_open() and self._on_popup_key(eve.keyval): return True

        match eve.keyval:
            case Gdk.KEY_Escape:
                if not self._on_cancel(): self._on_close()
            case Gdk.KEY_Tab | Gdk.KEY_ISO_Left_Tab:
                self._switch(is_line)
            case _ if self._on_key:
                # Note: Shortcuts would end up in the line otherwise, or change it.
                char = chr( Gdk.keyval_to_unicode(eve.keyval) )
                if not pressed & ~Gdk.ModifierType.SHIFT_MASK: self._on_key(char)
            case Gdk.KEY_Up | Gdk.KEY_KP_Up if is_line:
                self._browse(-1)
            case Gdk.KEY_Down | Gdk.KEY_KP_Down if is_line:
                self._browse(1)
            case _:
                return False

        return True

    def _on_key_release(self, widget, eve) -> bool:
        # Note: The editor toggles us on release too, so closing on press would
        #       have it get the release and open us again.
        keyval, modifiers = Gtk.accelerator_parse(BINDING)
        pressed           = eve.state & Gtk.accelerator_get_default_mod_mask()
        if not Gdk.keyval_to_lower(eve.keyval) == keyval or not pressed == modifiers:
            return False

        self._on_close()
        return True

    def _on_popup_key(self, keyval: int) -> bool:
        """ Returns False if the key isn't for the popup. """
        match keyval:
            case Gdk.KEY_Up | Gdk.KEY_KP_Up:
                self.popup.move(-1)
            case Gdk.KEY_Down | Gdk.KEY_KP_Down:
                self.popup.move(1)
            case Gdk.KEY_Tab:
                self._take()
            case Gdk.KEY_Return | Gdk.KEY_KP_Enter if not self.popup.is_done( self.entry.get_text() ):
                self._take()
            case Gdk.KEY_Escape:
                self.popup.close()
            case _:
                return False

        return True

    def _take(self):
        text, row = self.popup.get_taken()

        self.set_text(text)
        # Note: Goes on with what's in it.
        if row.is_folder: self._update_popup()

    def _on_changed(self, entry):
        # Note: Saves looking for what fits, as 'set_text' closes the popup.
        if self._is_typed: self._update_popup()

    def _update_popup(self):
        is_asked   = self.prompt_lbl.get_visible()
        completion = None if is_asked else self._complete( self.entry.get_text() )

        self.popup.open(completion) if completion else self.popup.close()

    def _switch(self, is_line: bool):
        if not is_line:
            self.focus()
            return

        if not self.output.is_visible(): return

        self.output.tree_view.grab_focus()

    def _remember(self, text: str):
        if not self._history[-1:] == [text]: self._history.append(text)

        self._index = len(self._history)

    def _browse(self, step: int):
        index = self._index + step
        if not 0 <= index <= len(self._history): return

        # Note: What was typed so far is still there on the way back.
        if self._index == len(self._history): self._draft = self.entry.get_text()

        self._index = index
        self.set_text( [ *self._history, self._draft ][index] )

    def set_callbacks(self, on_run: callable, on_cancel: callable, on_close: callable):
        """
            'on_run' gets what was typed. 'on_cancel' returns False if there was
            nothing to cancel.
        """
        self._on_run    = on_run
        self._on_cancel = on_cancel
        self._on_close  = on_close

    def set_completer(self, complete: callable):
        """ Gets the line, and returns a 'Completion', or None if nothing fits. """
        self._complete = complete

    def open(self, text: str):
        self._index = len(self._history)

        # Note: A replace can end after we were closed.
        self.output.set_visible( len(self.output.store) > 0 )
        self.set_text(text)
        self.show()
        self.focus()

    def start_command(self, name: str):
        self.hide_prompt()
        self.set_text(f"{name} ")
        self.focus()
        self._update_popup()

    def close(self):
        self.hide_prompt()
        self.popup.close()
        self.output.clear()
        self.output.hide()
        self.hide()

    def focus(self):
        self.entry.grab_focus_without_selecting()

    def set_text(self, text: str):
        """ Without the popup, which is for what the user types. """
        self._is_typed = False
        self.entry.set_text(text)
        self._is_typed = True

        self.popup.close()
        self.entry.set_position(-1)

    def show_prompt(self, text: str, on_key: callable = None):
        """ 'on_key' gets each character that's pressed, instead of the line. """
        self._on_key = on_key

        self.popup.close()
        self.prompt_lbl.set_text(text)
        self.prompt_lbl.show()

    def hide_prompt(self):
        self._on_key = None
        self.prompt_lbl.hide()
