# Python imports
import os

# Lib imports

# Application imports
from libs.event_factory import Event_Factory



class BuffersSearch:
    """ Lists the files that are open in Newton. """

    def __init__(self):
        super(BuffersSearch, self).__init__()

        self._emit_to: callable = None


    def set_event_hub(self, emit_to: callable):
        self._emit_to = emit_to

    def search(self, request):
        files = self._request("files", "get_files") or []
        view  = self._request("source_views", "get_active_view")

        request.add([
            {
                "label":    self._get_label(file, request.root),
                "buffer":   file.buffer,
                "selected": bool(view) and file.buffer == view.get_buffer()
            }
            for file in files
        ])
        request.finish()

    def stop(self):
        ...

    def _request(self, controller: str, event_type: str):
        event = Event_Factory.create_event(event_type)
        self._emit_to(controller, event)

        return event.response

    def _get_label(self, file, root: str) -> str:
        if file.fpath == "buffer": return file.fname
        if root and file.fpath.startswith(f"{root}{os.sep}"):
            return os.path.relpath(file.fpath, root)

        return file.fpath.replace(os.path.expanduser("~"), "~", 1)
