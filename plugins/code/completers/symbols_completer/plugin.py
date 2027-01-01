# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .provider import Provider



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.provider: Provider = None


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if not self.provider: return

        # Note: Files can have been changed elsewhere when coming back to the editor.
        if isinstance(event, Code_Event_Types.FocusedViewEvent):
            self.provider.response_cache.prepare( self._get_file( event.view.get_buffer() ) )
        elif isinstance(event, Code_Event_Types.TextChangedEvent):
            self.provider.response_cache.handle_change(event.buffer)
        elif isinstance(event, Code_Event_Types.FileTypeChangedEvent):
            self.provider.response_cache.prepare(event.file)

    def load(self):
        self.provider = Provider()
        self.provider.response_cache.set_file_callback(self._get_file)

        event = Event_Factory.create_event(
            "register_provider",
            provider_name = "Symbols Completer",
            provider      = self.provider,
            language_ids  = []
        )
        self.emit_to("completion", event)

        event = Event_Factory.create_event("get_files")
        self.emit_to("files", event)
        for file in event.response or []: self.provider.response_cache.prepare(file)

    def unload(self):
        event = Event_Factory.create_event(
            "unregister_provider",
            provider_name = "Symbols Completer"
        )
        self.emit_to("completion", event)

        self.provider.response_cache.close()
        self.provider = None

    def run(self):
        ...

    def _get_file(self, buffer):
        event = Event_Factory.create_event("get_file", buffer = buffer)
        self.emit_to("files", event)

        return event.response
