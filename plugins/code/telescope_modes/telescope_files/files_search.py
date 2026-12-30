# Python imports
import os
import subprocess

# Lib imports

# Application imports



COMMAND: list[str] = ["rg", "--files", "--null", "--sort", "path"]
CHUNK_SIZE: int    = 64 * 1024



class FilesSearch:
    """ Lists the files of a project. Ripgrep leaves out hidden and ignored ones. """

    def __init__(self):
        super(FilesSearch, self).__init__()

        self._process: subprocess.Popen = None


    def search(self, request):
        if not request.root:
            request.finish("No folder to search, save the file first")
            return

        try:
            self._process = subprocess.Popen(
                COMMAND,
                cwd    = request.root,
                stdin  = subprocess.DEVNULL,
                stdout = subprocess.PIPE,
                stderr = subprocess.DEVNULL
            )
        except FileNotFoundError:
            request.finish("Needs ripgrep (rg), which isn't installed")
            return

        self._read_files(self._process, request)

    def stop(self):
        if not self._process: return

        self._process.kill()
        self._process = None

    @daemon_threaded
    def _read_files(self, process: subprocess.Popen, request):
        rest = b""

        with process:
            while chunk := process.stdout.read1(CHUNK_SIZE):
                *paths, rest = (rest + chunk).split(b"\0")
                request.add([ self._to_item(path, request.root) for path in paths ])

                if request.is_done: process.kill()

        request.finish()

    def _to_item(self, path: bytes, root: str) -> dict:
        return {
            # Note: Names can have bytes that aren't text, which Gtk can't show.
            "label": path.decode(errors = "replace"),
            "path":  os.path.join( root, os.fsdecode(path) )
        }
