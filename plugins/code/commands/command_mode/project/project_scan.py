# Python imports
import json
import os
import subprocess
import sys

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import FileChange
from ..substitution import LineChange
from .scan_result import ScanResult



SCRIPT: str = os.path.join( os.path.dirname( os.path.realpath(__file__) ), "scan_process.py" )



class ProjectScan:
    """
        Finds what to replace in the files of a project. Has a process of its own, as
        a regex can take very long, and Python would keep Newton waiting on it.
    """

    def __init__(self, options: dict, on_done: callable):
        """
            'options' are those of 'scan' in the script. 'on_done' gets a 'ScanResult'.
        """
        super(ProjectScan, self).__init__()

        self._on_done: callable         = on_done
        self._is_stopped: bool          = False
        self._process: subprocess.Popen = subprocess.Popen(
            [ sys.executable or "python3", "-B", SCRIPT ],
            stdin  = subprocess.PIPE,
            stdout = subprocess.PIPE,
            stderr = subprocess.DEVNULL
        )

        self._read(options)


    def stop(self):
        self._is_stopped = True
        self._process.kill()

    @daemon_threaded
    def _read(self, options: dict):
        result = ScanResult()

        with self._process as process:
            try:
                process.stdin.write( json.dumps(options).encode() )
                process.stdin.close()
            except OSError:
                # Note: It was stopped already.
                ...

            for output in process.stdout:
                if self._is_stopped: break

                message = json.loads(output)
                if "path" in message:
                    changes = [ LineChange(*change) for change in message["changes"] ]
                    result.files.append( self._to_file(message, changes) )
                    result.lines.append(changes)
                    continue

                result.error   = message.get("error", "")
                result.skipped = message.get("skipped", 0)

        GLib.idle_add(self._finish, result)

    def _to_file(self, message: dict, changes: list[LineChange]) -> FileChange:
        edits = [ tuple(edit) for change in changes for edit in change.edits ]
        return FileChange( message["path"], message["text"], edits )

    def _finish(self, result: ScanResult) -> bool:
        if not self._is_stopped: self._on_done(result)
        return False
