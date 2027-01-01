# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .dto import Theme
from .painter import Painter
from .style_schemes import StyleSchemes
from .theme_command import ThemeCommand
from .theme_menu import ThemeMenu
from .themes import Themes



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.themes: Themes             = None
        self.style_schemes: StyleSchemes = None
        self.painter: Painter           = None
        self.command: ThemeCommand      = None


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if not self.painter: return

        if isinstance(event, Code_Event_Types.CreatedSourceViewEvent):
            if self.themes.is_on: self.painter.add_view(event.view)
        elif isinstance(event, Code_Event_Types.FocusedViewEvent):
            # Note: Nothing tells of the others until one had the focus.
            self._add_views()
            self.painter.reload()
        elif isinstance(event, Code_Event_Types.RemovedSourceViewEvent):
            self.painter.remove_view(event.view)
        elif isinstance(event, Code_Event_Types.RemovedFileEvent):
            self.painter.remove_buffer(event.file.buffer)
        elif isinstance(event, Code_Event_Types.PopulateSourceViewPopupEvent):
            self._extend_menu(event)
        # Note: Command mode registers it, so it only exists while that is loaded.
        elif hasattr(Code_Event_Types, "RequestModeCommandsEvent") \
            and isinstance(event, Code_Event_Types.RequestModeCommandsEvent):
            self._register_command()

    def load(self):
        self.themes        = Themes()
        self.style_schemes = StyleSchemes()
        self.painter       = Painter()
        self.command       = ThemeCommand(self.themes)

        self.command.set_callbacks(self.set_theme, self.set_on)
        self.themes.load()
        self.painter.set_look( self.style_schemes.get_look(self.themes.picked) )

        self._add_views()
        if hasattr(Code_Event_Types, "RegisterModeCommandEvent"): self._register_command()

    def unload(self):
        if hasattr(Code_Event_Types, "UnregisterModeCommandEvent"):
            self.emit( Event_Factory.create_event(
                "unregister_mode_command", name = self.command.name
            ) )

        self._close_painter()

        self.themes        = None
        self.style_schemes = None
        self.painter       = None
        self.command       = None

    def run(self):
        ...

    def set_theme(self, theme: Theme):
        self.painter.set_look( self.style_schemes.get_look(theme) )
        self.themes.pick(theme)
        self._add_views()

    def set_on(self, is_on: bool):
        """ Newton's own style is used while it's off. """
        if is_on:
            self.set_theme(self.themes.picked)
            return

        self.themes.pick(self.themes.picked, is_on = False)
        self._close_painter()

    def _close_painter(self):
        event = Event_Factory.create_event("get_files")
        self.emit_to("files", event)
        self.painter.close([ file.buffer for file in event.response or [] ])

    def _add_views(self):
        if not self.themes.is_on: return

        event = Event_Factory.create_event("get_source_views")
        self.emit_to("source_views", event)

        for view in event.response or []: self.painter.add_view(view)

    def _extend_menu(self, event: Code_Event_Types.PopulateSourceViewPopupEvent):
        item = ThemeMenu(
            self.themes.get_all(), self.themes.picked if self.themes.is_on else None
        )
        item.set_callbacks(self.set_theme, self.set_on)
        event.menu.append(item)

    def _register_command(self):
        event = Event_Factory.create_event(
            "register_mode_command",
            name    = self.command.name,
            help    = self.command.help,
            handler = self.command
        )
        self.emit(event)
