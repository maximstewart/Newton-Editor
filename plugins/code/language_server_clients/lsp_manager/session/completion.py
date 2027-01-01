# Python imports
import time

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import CompletionRequest, Spot
from ..word import get_spot



# Note: In milliseconds. Has letters that come right after each other asked for at once.
ASK_DELAY: int        = 50
# Note: In seconds. A server that never answers must not hold up all others.
ANSWER_TIMEOUT: float = 5.0

# Note: The LSP's numbers for why we ask.
INVOKED: int    = 1
TRIGGERED: int  = 2
INCOMPLETE: int = 3



class Completion:
    """
        Decides when to ask a server for completion. That's once per word, and right
        after the server's trigger characters. The list is narrowed down by us while
        typing on, unless the server said that it isn't complete.

        There's only one request at a time, so that slow servers don't fall behind.
    """

    def __init__(self, session):
        super(Completion, self).__init__()

        self.session                     = session

        self._file                       = None
        # Note: The last one, also once it's answered.
        self._request: CompletionRequest = None
        self._is_waiting: bool           = False
        self._is_forced: bool            = False
        self._timeout_id: int            = None


    def change(self, file):
        """ Something was typed or removed. """
        spot = self._get_spot(file)
        # Note: Only once in another word, as taking an entry first removes what was typed.
        if self._request and self._request.is_answered \
            and not self._request.spot.is_same_word(spot):
            self._request = None

        is_trigger = not spot.prefix and self._is_wanted(spot)
        if self._timeout_id and file == self._file and not is_trigger: return

        self._clear_timeout()
        self._file       = file
        # Note: Not right away, as edits that aren't typed cancel it once they're done.
        self._timeout_id = GLib.timeout_add(0 if is_trigger else ASK_DELAY, self._on_typed)

    def ask(self, file):
        """ The user wants a new list, for whatever is at the cursor. """
        self._clear_timeout()
        self._file = file
        self.session.documents.flush_file(file)
        self._request_or_wait(self._get_spot(file), is_forced = True)

    def handle_answer(self, message_id: int, result: dict | list) -> Spot:
        """ Returns what the answer is for, or None if it isn't needed anymore. """
        request = self._request
        if not self._is_current(message_id): return

        request.is_answered   = True
        request.is_incomplete = isinstance(result, dict) and bool( result.get("isIncomplete") )
        spot                  = self._get_spot(request.file)
        is_wanted             = request.fits(spot)

        if self._is_waiting:
            self._ask_for_waiting()
        elif is_wanted and not request.covers(spot):
            self._file = request.file
            self.session.documents.flush_file(request.file)
            self._ask(spot, INCOMPLETE)

        return request.spot if is_wanted else None

    def handle_error(self, message_id: int, is_ignored: bool):
        if not self._is_current(message_id): return

        # Note: Otherwise it'd fail, and say so, for each letter of the word.
        self._request.is_answered = True
        if is_ignored: self._request = None
        if self._is_waiting: self._ask_for_waiting()

    def cancel(self):
        if self._is_pending(): self._send_cancel()
        self.reset()

    def reset(self):
        self._clear_timeout()

        self._file       = None
        self._request    = None
        self._is_waiting = False
        self._is_forced  = False

    def uses(self, file) -> bool:
        return file == self._file or bool(self._request) and file == self._request.file

    def _on_typed(self) -> bool:
        self._timeout_id = None
        # Note: The user asked for a list, so it comes whatever is at the cursor.
        if self._is_waiting and self._is_forced: return False

        spot = self._get_spot(self._file)

        if not self._is_wanted(spot):
            self._is_waiting = False
            return False

        if self._request and self._request.covers(spot):
            self._is_waiting = False
            return False

        # Note: Its text is sent once it's asked for, and not for each letter until then.
        if self._is_waiting and self._is_pending() and not self._request.fits(spot): return False

        # Note: Loading a file also signals inserts. Those match what was
        #       already sent and so must not pop up completion.
        if not self.session.documents.flush_file(self._file): return False

        self._request_or_wait(spot)

        return False

    def _request_or_wait(self, spot: Spot, is_forced: bool = False):
        if not self._is_pending():
            self._ask( spot, self._get_kind(spot, is_forced) )
            return

        # Note: The one that we wait for brings just what's wanted.
        if self._request.fits(spot): return

        if not self._is_waiting: self._send_cancel()
        self._is_waiting = True
        self._is_forced  = is_forced

    def _ask_for_waiting(self):
        spot             = self._get_spot(self._file)
        is_forced        = self._is_forced
        self._is_waiting = False
        self._is_forced  = False

        if not is_forced and not self._is_wanted(spot): return

        self.session.documents.flush_file(self._file)
        self._ask( spot, self._get_kind(spot, is_forced) )

    def _ask(self, spot: Spot, kind: int):
        context = { "triggerKind": kind }
        if kind == TRIGGERED: context["triggerCharacter"] = spot.char_before

        self._is_waiting = False
        self._request    = None
        is_sent          = self.session.send("_lsp_completion", {
            "uri":     self.session.documents.get_uri(self._file),
            "line":    spot.line,
            "column":  spot.column + len(spot.prefix),
            "context": context
        })
        if not is_sent: return

        self._request = CompletionRequest(
            id   = self.session.client.get_last_id(),
            file = self._file,
            spot = spot
        )

    def _get_kind(self, spot: Spot, is_forced: bool) -> int:
        if is_forced or spot.prefix: return INVOKED
        return TRIGGERED

    def _get_spot(self, file) -> Spot:
        buffer = file.buffer
        return get_spot( buffer, buffer.get_iter_at_mark( buffer.get_insert() ) )

    def _is_wanted(self, spot: Spot) -> bool:
        # Note: Numbers look like words too.
        if spot.prefix: return not spot.prefix[0].isdigit()
        return spot.char_before in self.session.trigger_characters

    def _is_pending(self) -> bool:
        if not self._request or self._request.is_answered: return False
        return time.monotonic() - self._request.asked_at < ANSWER_TIMEOUT

    def _is_current(self, message_id: int) -> bool:
        request = self._request
        return bool(request) and not request.is_answered and request.id == message_id

    def _send_cancel(self):
        self.session.send("_lsp_cancel", self._request.id)

    def _clear_timeout(self):
        if self._timeout_id is None: return

        GLib.source_remove(self._timeout_id)
        self._timeout_id = None
