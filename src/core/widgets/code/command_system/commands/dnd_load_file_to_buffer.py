# Python imports

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import GtkSource
from gi.repository import Gio

# Application imports



def execute(
    view: GtkSource.View,
    uri: str,
    *args,
    **kwargs
):
    logger.debug("Command: DnD Load File To Buffer")
    file  = view.command.new_file(view)
    gfile = Gio.File.new_for_uri(uri)

    view.command.exec_with_args(
        "load_file",
        view, gfile, file
    )

    view.command.exec_with_args("show_file", view, file)
