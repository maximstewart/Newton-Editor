# Python imports
import time

# Lib imports
from gi.repository import GLib

# Application imports



INTERVAL: int = 10



class PauseWatch:
    """ Finds out for how long Newton didn't react at most, in a 'with' block. """

    def __init__(self):
        super(PauseWatch, self).__init__()

        self.longest: float = 0
        self._last: float   = 0
        self._id: int       = None


    def __enter__(self):
        self._last = time.monotonic()
        self._id   = GLib.timeout_add(INTERVAL, self._on_tick)

        return self

    def __exit__(self, *args):
        self._on_tick()
        GLib.source_remove(self._id)

    def _on_tick(self) -> bool:
        now          = time.monotonic()
        self.longest = max(self.longest, now - self._last)
        self._last   = now

        return True
