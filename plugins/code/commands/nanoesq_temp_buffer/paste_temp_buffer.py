# Python imports

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import GLib
from gi.repository import GtkSource

# Application imports
from core.widgets.code.edit_coordinator import EditOperation

from .helpers import clear_temp_cut_buffer_delayed, set_temp_cut_buffer_delayed


class Handler2:
    @staticmethod
    def execute(
        view: GtkSource.View,
        *args,
        **kwargs
    ):
        logger.debug("Command: Paste Temp Buffer")
        if not hasattr(view, "_cut_temp_timeout_id"): return
        if not hasattr(view, "_cut_buffer"): return
        if not view._cut_buffer: return

        clear_temp_cut_buffer_delayed(view)

        buffer        = view.get_buffer()
        insert_itr    = buffer.get_iter_at_mark( buffer.get_insert() )
        insert_offset = insert_itr.get_offset()
        coordinator   = buffer.edit_coordinator

        plan = coordinator.create_plan()
        plan.operations.append(
            EditOperation.insert(insert_offset, view._cut_buffer)
        )
        coordinator.commit(plan)

        set_temp_cut_buffer_delayed(view)
