# Python imports

# Lib imports

# Application imports
from .base_handler import BaseHandler
from .default import DefaultHandler



class ResponseRegistry:
    """ Maps languages to handlers and is the 'context' handlers emit through. """

    def __init__(self, emit: callable, emit_to: callable, provider):
        super(ResponseRegistry, self).__init__()

        self.emit: callable       = emit
        self.emit_to: callable    = emit_to
        self._provider            = provider

        self._instances: dict     = {}
        self._lang_handlers: dict = {}


    def register_handler(self, lang_id: str, handler_cls: type[BaseHandler]):
        self._instances.pop(lang_id, None)
        self._lang_handlers[lang_id] = handler_cls or DefaultHandler

    def unregister_handler(self, lang_id: str):
        self._instances.pop(lang_id, None)
        self._lang_handlers.pop(lang_id, None)

    def get_handler(self, lang_id: str) -> BaseHandler:
        if lang_id in self._instances: return self._instances[lang_id]

        handler = self._lang_handlers.get(lang_id, DefaultHandler)()
        handler.set_context(self)
        handler.set_response_cache(self._provider.response_cache)

        self._instances[lang_id] = handler

        return handler
