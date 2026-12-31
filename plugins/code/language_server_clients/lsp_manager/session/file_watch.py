# Python imports
import subprocess
from pathlib import Path

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from .file_pattern import FilePattern



SCAN_TIMEOUT: int  = 30

# Note: Big, changing a lot, and of no interest to servers.
SKIPPED: list[str] = [
    ".git", "node_modules", "__pycache__", ".venv", "venv", ".godot", ".import"
]

CREATED: int       = 1
CHANGED: int       = 2
DELETED: int       = 3



class FileWatch:
    """
        Tells a server which files were changed by others, such as git. Compares the
        workspace with how it was before, as watching every folder takes a lot for
        big projects. Does nothing for servers that didn't ask for it.
    """

    def __init__(self, session):
        super(FileWatch, self).__init__()

        self.session                                 = session

        # Note: By the id that the server gave them.
        self._patterns: dict[str, list[FilePattern]] = {}
        self._files: dict[bytes, bytes]              = None
        self._waiting: list[callable]                = []
        self._is_scanning: bool                      = False


    def register(self, _id: str, options: dict):
        self._patterns[_id] = [
            FilePattern(watcher, self.session.config.workspace_path)
            for watcher in options.get("watchers") or []
        ]

        # Note: What's there now is what later changes are told by.
        if self._files is None: self.check()

    def unregister(self, _id: str):
        self._patterns.pop(_id, None)

    def check(self, on_done: callable = None):
        """ 'on_done' is called once the server was told, if there is anything to tell. """
        if not self._patterns:
            if on_done: on_done()
            return

        # Note: A scan that's under way could be past what has changed since.
        self._waiting.append(on_done)
        if not self._is_scanning: self._start_scan()

    def _start_scan(self):
        waiting           = self._waiting
        self._waiting     = []
        self._is_scanning = True

        self._scan(self.session.config.workspace_path, waiting)

    @daemon_threaded
    def _scan(self, folder: str, waiting: list[callable]):
        names   = [ part for name in SKIPPED for part in ["-o", "-name", name] ][1:]
        command = [
            "find", folder, "-type", "d", "(", *names, ")", "-prune",
            "-o", "-type", "f", "-printf", r"%p\0%T@ %s\0"
        ]

        files = None
        try:
            # Note: It fails if a folder can't be read, but still lists the others.
            result = subprocess.run(
                command,
                stdout  = subprocess.PIPE,
                stderr  = subprocess.DEVNULL,
                timeout = SCAN_TIMEOUT
            )
            parts  = result.stdout.split(b"\0")
            files  = dict( zip(parts[::2], parts[1::2]) )
        except (OSError, subprocess.TimeoutExpired) as e:
            logger.warning(f"LSP: Couldn't look for changed files: {repr(e)}")

        GLib.idle_add(self._on_scanned, files, waiting)

    def _on_scanned(self, files: dict[bytes, bytes], waiting: list[callable]) -> bool:
        self._is_scanning = False

        if files is not None:
            if self._files is not None: self._tell( self._get_changes(files) )
            self._files = files

        for on_done in filter(None, waiting):
            on_done()

        if self._waiting and not self._is_scanning: self._start_scan()

        return False

    def _get_changes(self, files: dict[bytes, bytes]) -> dict[bytes, int]:
        changes = {
            path: CHANGED if path in self._files else CREATED
            for path, state in files.items() if not self._files.get(path) == state
        }
        changes.update({ path: DELETED for path in self._files if not path in files })

        return changes

    def _tell(self, changes: dict[bytes, int]):
        patterns = [ pattern for group in self._patterns.values() for pattern in group ]
        wanted   = [
            { "uri": Path(path).as_uri(), "type": change_type }
            for path, change_type in self._decode(changes)
            if any( pattern.matches(path, change_type) for pattern in patterns )
        ]

        if wanted: self.session.send("_lsp_did_change_watched_files", wanted)

    def _decode(self, changes: dict[bytes, int]) -> list[tuple[str, int]]:
        return [
            ( path.decode(errors = "surrogateescape"), change_type )
            for path, change_type in changes.items()
        ]
