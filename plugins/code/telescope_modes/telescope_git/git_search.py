# Python imports
import os
import subprocess

# Lib imports

# Application imports



# Note: Without the option it could get in the way of git commands of the user.
COMMAND: list[str] = [
    "git", "--no-optional-locks", "status",
    "--porcelain=v1", "-z", "--untracked-files=all"
]

STATES: dict[str, str]     = {
    "?": "New, untracked",
    "A": "New",
    "R": "Renamed",
    "C": "Copied",
    "M": "Changed",
    "T": "Changed"
}
CONFLICTS: tuple[str, ...] = ("DD", "AU", "UD", "UA", "DU", "AA", "UU")



class GitSearch:
    """ Lists the files that differ from the last commit. """

    def __init__(self):
        super(GitSearch, self).__init__()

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
            request.finish("Needs git, which isn't installed")
            return

        self._read_files(self._process, request)

    def stop(self):
        if not self._process: return

        self._process.kill()
        self._process = None

    @daemon_threaded
    def _read_files(self, process: subprocess.Popen, request):
        output, _ = process.communicate()

        if process.returncode:
            request.finish("Not a git repository")
            return

        request.add( self._to_items(output, request.root) )
        request.finish()

    def _to_items(self, output: bytes, root: str) -> list[dict]:
        items  = []
        fields = iter( output.split(b"\0") )

        for field in fields:
            if not field: continue

            state = field[:2].decode()
            path  = field[3:]
            # Note: The name it had before comes as a field of its own.
            if "R" in state or "C" in state: next(fields, None)

            fpath = os.path.join( root, os.fsdecode(path) )
            # Note: Deleted files can't be opened.
            if not os.path.isfile(fpath): continue

            items.append({
                "label":  path.decode(errors = "replace"),
                "detail": self._get_state(state),
                "path":   fpath
            })

        return items

    def _get_state(self, state: str) -> str:
        if state in CONFLICTS: return "Conflict"

        for key, name in STATES.items():
            if key in state: return name

        return "Changed"
