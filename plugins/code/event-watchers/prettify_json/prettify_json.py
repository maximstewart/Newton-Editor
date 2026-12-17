# Python imports
import json

# Lib imports
import gi

gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from core.widgets.code.edit_coordinator import EditOperation



def add_prettify_json(buffer, menu):
    def on_prettify_json(menuitem, buffer):
        start_itr, \
        end_itr = buffer.get_start_iter(), buffer.get_end_iter()
        data    = buffer.get_text(start_itr, end_itr, False)
        text    = json.dumps(json.loads(data), separators = (',', ':'), indent = 4)

        coordinator = buffer.edit_coordinator
        plan        = coordinator.create_plan()
        plan.operations.append(
            EditOperation.replace(0, plan.length, text)
        )
        coordinator.commit(plan)

    item = Gtk.MenuItem(label = "Prettify JSON")
    item.connect("activate", on_prettify_json, buffer)
    menu.append(item)