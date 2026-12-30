# Python imports
import threading

# Lib imports
import gi

from gi.repository import GLib

# Application imports



FLUSH_DELAY: int = 20



class SearchRequest:
    """
        What a search gets to know what to look for, and to send what it found.
        'add' and 'finish' can be called from any thread.
    """

    def __init__(self, query: str, root: str, limit: int):
        super(SearchRequest, self).__init__()

        self.query: str            = query
        self.root: str             = root
        self.is_full: bool         = False
        self.is_cancelled: bool    = False

        self._limit: int           = limit
        self._count: int           = 0
        self._items: list[dict]    = []
        self._is_finished: bool    = False
        self._is_queued: bool      = False
        self._message: str         = ""
        self._lock                 = threading.Lock()
        self._on_items: callable   = None
        self._on_finish: callable  = None


    def set_callbacks(self, on_items: callable, on_finish: callable):
        self._on_items  = on_items
        self._on_finish = on_finish

    @property
    def is_done(self) -> bool:
        """ Nothing more is wanted, so the search can stop. """
        return self.is_cancelled or self.is_full

    def add(self, items: list[dict]):
        with self._lock:
            space = self._limit - self._count
            if len(items) > space: self.is_full = True

            self._items += items[:space]
            self._count += len( items[:space] )
            self._queue_flush()

    def finish(self, message: str = ""):
        """ The message is shown instead of the number of results. """
        with self._lock:
            self._is_finished = True
            self._message     = message
            self._queue_flush()

    def cancel(self):
        self.is_cancelled = True

    def _queue_flush(self):
        # Note: Searches can send items one at a time, faster than Gtk can show.
        if self._is_queued: return

        self._is_queued = True
        GLib.timeout_add(FLUSH_DELAY, self._flush)

    def _flush(self) -> bool:
        with self._lock:
            items, self._items = self._items, []
            is_finished        = self._is_finished
            self._is_queued    = False

        if self.is_cancelled: return False

        if items: self._on_items(items)
        if is_finished: self._on_finish(self._message)

        return False
