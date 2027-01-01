# Python imports
from urllib.parse import unquote

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import PositionQuery
from ..lsp.config import get_file_uri



SYNC_DELAY: int = 600



class Document:
    def __init__(self, file):
        super(Document, self).__init__()

        self.uri: str       = get_file_uri(file.fpath)
        self.text: str      = ""
        self.is_dirty: bool = False



class DocumentSync:
    """
        Keeps a server's view of open files matched to the editor's buffers.

        Changes only mark a file as dirty and the whole text is sent once edits
        pause, or right before asking the server something. Insert events arrive
        late (idle_add) while deletes do not, so replaying them as ranges can not
        be trusted to match the buffer.
    """

    def __init__(self, session):
        super(DocumentSync, self).__init__()

        self.session          = session

        self._documents: dict = {}
        self._timeout_id: int = None


    def open(self, file):
        if file in self._documents: return
        if file.fpath == "buffer":  return
        if not file.ftype == self.session.lang_id: return

        document      = Document(file)
        document.text = self._get_text(file)

        is_sent = self.session.send("_lsp_did_open", {
            "uri":         document.uri,
            "language_id": self.session.lang_id,
            "text":        document.text
        })
        if not is_sent: return

        self._documents[file] = document

    def close(self, file):
        document = self._documents.pop(file, None)
        if not document: return

        if self.session.completion.uses(file):
            self.cancel_completion()

        self.session.send("_lsp_did_close", { "uri": document.uri })
        self.session.client.doc_vers.pop(document.uri, None)

    def rename(self, file):
        document = self._documents.get(file)
        if not document: return
        if document.uri == get_file_uri(file.fpath): return

        self.close(file)
        self.open(file)

    def change(self, file):
        document = self._documents.get(file)
        if not document: return

        document.is_dirty = True

        self._clear_timeout()
        self._timeout_id = GLib.timeout_add(SYNC_DELAY, self._on_edits_paused)
        self.session.completion.change(file)

    def complete(self, file):
        """ Asks for completion, whatever is at the cursor. """
        if file in self._documents: self.session.completion.ask(file)

    def save(self, file):
        document = self._documents.get(file)
        if not document: return

        self.cancel_completion()
        self.flush()
        self.session.send("_lsp_did_save", {
            "uri":  document.uri,
            "text": document.text
        })

    def request(self, query: PositionQuery) -> bool:
        document = self._documents.get(query.file)
        if not document: return False

        self.cancel_completion()
        self.flush()

        return self._send_position(document, query)

    def get_uri(self, file) -> str:
        document = self._documents.get(file)
        return document.uri if document else ""

    def get_file(self, uri: str):
        # Note: Servers may not escape characters the same as us.
        for file, document in self._documents.items():
            if unquote(document.uri) == unquote(uri): return file

    def flush(self):
        for file in list(self._documents):
            self.flush_file(file)

    def cancel_completion(self):
        self.session.completion.cancel()

    def reset(self):
        self._clear_timeout()
        self.session.completion.reset()
        self._documents.clear()
        self.session.client.doc_vers.clear()

    def flush_file(self, file) -> bool:
        """ Returns True if the server needed and was sent new text. """
        document = self._documents[file]
        if not document.is_dirty: return False

        document.is_dirty = False
        text              = self._get_text(file)
        if text == document.text: return False

        doc_vers               = self.session.client.doc_vers
        version                = doc_vers.get(document.uri, 0) + 1
        doc_vers[document.uri] = version

        is_sent = self.session.send("_lsp_did_change", {
            "uri":         document.uri,
            "language_id": self.session.lang_id,
            "version":     version,
            "text":        text
        })
        if is_sent:
            document.text = text

        return is_sent

    def _on_edits_paused(self) -> bool:
        self._timeout_id = None
        self.flush()

        return False

    def _send_position(self, document: Document, query: PositionQuery) -> bool:
        return self.session.send(query.method, {
            "uri":         document.uri,
            "language_id": self.session.lang_id,
            "version":     self.session.client.doc_vers.get(document.uri, 0),
            "line":        query.line,
            "column":      query.column
        })

    def _clear_timeout(self):
        if self._timeout_id is None: return

        GLib.source_remove(self._timeout_id)
        self._timeout_id = None

    def _get_text(self, file) -> str:
        return file.buffer.get_text(*file.buffer.get_bounds(), True)
