# Python imports
import json

# Lib imports
import gi

gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from libs.event_factory import Event_Factory



def add_prettify_json(buffer, menu, emit_to):
    def on_prettify_json(menuitem, buffer):
        start_itr, \
        end_itr = buffer.get_start_iter(), buffer.get_end_iter()
        data    = buffer.get_text(start_itr, end_itr, False)
        text    = json.dumps(json.loads(data), separators = (',', ':'), indent = 4)

        event = Event_Factory.create_event(
            "edit_ranges",
            buffer = buffer,
            ranges = [ (0, buffer.get_char_count(), text) ],
            reason = "prettify_json"
        )
        emit_to("editing", event)

    item = Gtk.MenuItem(label = "Prettify JSON")
    item.connect("activate", on_prettify_json, buffer)
    menu.append(item)
