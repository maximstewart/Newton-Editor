# Python imports

# Lib imports
import gi
gi.require_version('GtkSource', '4')
from gi.repository.GtkSource import Map
from gi.repository import Pango

# Application imports
from .layout_wait import LayoutWait
from .scrubber import Scrubber



class CodeMiniMap(Map):
    def __init__(self):
        super(CodeMiniMap, self).__init__()

        self.scrubber: Scrubber      = Scrubber(self)
        self.layout_wait: LayoutWait = LayoutWait(self)

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()

        self.show()


    def _setup_styling(self):
        ctx = self.get_style_context()
        ctx.add_class("mini-view")

        self.set_hexpand(False)
        self._set_font_desc()

    def _setup_signals(self):
        self.layout_wait.set_callback(self.scrubber.queue_sync)

        self.connect("button-press-event", self._on_button_press)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("button-release-event", self._on_button_release)
        self.connect("size-allocate", self.scrubber.queue_sync)
        self.connect("destroy", self._on_destroy)
        self.get_vadjustment().connect("changed", self.scrubber.queue_sync)

    def _subscribe_to_events(self):
        event_system.subscribe(f"set-mini-view", self.set_smini_view)

    def _load_widgets(self):
        ...

    def _set_font_desc(self):
        default_font = 'Monospace 1'
        desc         = Pango.FontDescription(default_font)

        desc.set_size(Pango.SCALE) # Set size to 1pt
        desc.set_family('BuilderBlocks,' + desc.get_family())
        self.set_property('font-desc', desc)

    def set_smini_view(self, source_view):
        if source_view == self.get_view(): return

        is_new_buffer = not source_view.get_buffer() == self.get_buffer()

        # Note: Set first, as its handlers must run before ours.
        self.set_view(source_view)
        self.scrubber.set_view(source_view)
        self.layout_wait.set_view(source_view, is_new_buffer)

    def _on_button_press(self, widget, eve) -> bool:
        return self.scrubber.press(eve)

    def _on_motion(self, widget, eve) -> bool:
        return self.scrubber.drag(eve)

    def _on_button_release(self, widget, eve):
        self.scrubber.release()

    def _on_destroy(self, widget):
        event_system.unsubscribe("set-mini-view", self.set_smini_view)
        self.scrubber.clear()
        self.layout_wait.clear()
