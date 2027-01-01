# Python imports
import logging

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types



class Log:
    """ Tells the user what happens, through Partagaz if it's loaded. """

    def __init__(self):
        super(Log, self).__init__()

        self._emit: callable = None


    def set_event_hub(self, emit: callable):
        self._emit = emit

    def info(self, source: str, message: str):
        self.add(source, logging.INFO, message)

    def warning(self, source: str, message: str):
        self.add(source, logging.WARNING, message)

    def error(self, source: str, message: str):
        self.add(source, logging.ERROR, message)

    def add(self, source: str, level: int, message: str):
        # Note: Partagaz registers this, so it only exists while it's loaded.
        is_reported = hasattr(Code_Event_Types, "LogMessageEvent")

        # Note: Partagaz also listens to the logger. The flag keeps it from
        #       showing this twice.
        logger.log(
            level, f"Symbols ({source}): {message}", extra = { "is_reported": is_reported }
        )
        if not is_reported: return

        event = Event_Factory.create_event(
            "log_message",
            source  = source,
            level   = level,
            message = message
        )
        self._emit(event)
