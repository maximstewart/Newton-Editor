# Python imports

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from ..command_helpers import update_info_bar_if_focused



def execute(
    view: GtkSource.View,
    language_id: str,
    *args,
    **kwargs
):
    """ Without an id it goes back to detecting it. """
    logger.debug("Command: Set File Type")
    file = view.command.get_file(view)

    file.set_language_id(language_id)
    update_info_bar_if_focused(view.command, view)
