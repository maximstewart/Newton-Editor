# Python imports
from base64 import b64decode
import json
import os
import subprocess

# Lib imports

# Application imports



COMMAND: list[str]   = ["rg", "--json", "--smart-case"]
MAX_TEXT_LENGTH: int = 300
# Note: How much to keep before the match in lines that are too long.
TEXT_BEFORE: int     = 40



class RipgrepSearch:
    """ Finds text in the files of a project, by a regex or literally. """

    def __init__(self):
        super(RipgrepSearch, self).__init__()

        self._process: subprocess.Popen = None


    def search(self, request):
        if not request.root:
            request.finish("No folder to search, save the file first")
            return

        try:
            self._process = self._start(request, [])
        except FileNotFoundError:
            request.finish("Needs ripgrep (rg), which isn't installed")
            return

        self._read_matches(self._process, request)

    def stop(self):
        if not self._process: return

        self._process.kill()
        self._process = None

    def _start(self, request, options: list[str]) -> subprocess.Popen:
        return subprocess.Popen(
            [*COMMAND, *options, "--regexp", request.query, "./"],
            cwd    = request.root,
            stdin  = subprocess.DEVNULL,
            stdout = subprocess.PIPE,
            stderr = subprocess.DEVNULL
        )

    @daemon_threaded
    def _read_matches(self, process: subprocess.Popen, request):
        has_output = self._read_output(process, request)

        # Note: Even without matches it ends with a summary, unless the regex is
        #       invalid. That happens a lot while typing one, or to find 'foo('.
        if not has_output and not request.is_done:
            self._process = process = self._start(request, ["--fixed-strings"])
            # Note: We may have been stopped just before it could be.
            if request.is_done: process.kill()

            self._read_output(process, request)

        request.finish()

    def _read_output(self, process: subprocess.Popen, request) -> bool:
        has_output = False

        with process:
            for line in process.stdout:
                has_output = True

                if request.is_done:
                    process.kill()
                    break

                message = json.loads(line)
                if message["type"] == "match":
                    request.add([ self._to_item(message["data"], request.root) ])

        return has_output

    def _to_item(self, match: dict, root: str) -> dict:
        path   = self._to_bytes( match["path"] ).removeprefix(b"./")
        text   = self._to_bytes( match["lines"] )
        start  = match["submatches"][0]["start"] if match["submatches"] else 0
        # Note: Ripgrep counts bytes.
        column = len( text[:start].decode(errors = "replace") )
        line   = match["line_number"]

        return {
            "label":  f"{path.decode(errors = 'replace')}:{line}",
            "detail": self._shorten( text.decode(errors = "replace"), column ),
            "path":   os.path.join( root, os.fsdecode(path) ),
            "line":   line - 1,
            "column": column
        }

    def _to_bytes(self, data: dict) -> bytes:
        """ Has 'bytes' instead of 'text' if it isn't valid UTF-8. """
        return data["text"].encode() if "text" in data else b64decode( data["bytes"] )

    def _shorten(self, text: str, column: int) -> str:
        if len(text) > MAX_TEXT_LENGTH:
            text = text[max(0, column - TEXT_BEFORE):][:MAX_TEXT_LENGTH]

        return text.split("\n")[0].replace("\0", "").strip()
