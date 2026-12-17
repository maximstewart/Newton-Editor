# Python imports

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports



def execute(
    view: GtkSource.View,
    *args,
    **kwargs
):
    logger.debug("Command: Buffer Undo")

    buffer       = view.get_buffer()
    undo_manager = buffer.get_undo_manager()

    if undo_manager.can_undo():
        buffer.is_in_history_action = True
        try:
            buffer.undo()
        finally:
            buffer.is_in_history_action = False
