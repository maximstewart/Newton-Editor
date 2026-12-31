# Python imports
import re

from pathlib import Path

# Lib imports

# Application imports



PROJECT_FILE: str    = "project.godot"
SETTINGS_FOLDER: str = "~/.config/godot"
DEFAULT_PORT: int    = 6006
VERSION_PATTERN      = re.compile(r'^config/features=.*?"(\d+)\.(\d+)', re.MULTILINE)
PORT_PATTERN         = re.compile(r"^network/debug_adapter/remote_port = (\d+)", re.MULTILINE)



class GodotProject:
    """ What a project's own files, and the settings of its editor, tell. """

    def __init__(self, path: str):
        """ Of any file in the project. """
        super(GodotProject, self).__init__()

        self.folder: Path             = self._find( Path(path) )
        self.version: tuple[int, int] = self._get_version()


    def is_found(self) -> bool:
        return not self.folder is None

    def get_file(self) -> str:
        return str(self.folder / PROJECT_FILE)

    def get_scene(self, path: str) -> str:
        """ Returns 'main' if it's not about a certain one. """
        if not path.endswith( (".tscn", ".scn") ): return "main"
        return f"res://{ Path(path).relative_to(self.folder).as_posix() }"

    def get_port(self) -> int:
        """ Of the editor's debug server. """
        major, minor = self.version
        # Note: The first few versions shared their settings.
        name         = f"{major}.{minor}" if self.version >= (4, 3) else f"{major}"
        path         = Path(SETTINGS_FOLDER).expanduser() / f"editor_settings-{name}.tres"
        found        = PORT_PATTERN.search( self._read(path) )

        return int( found.group(1) ) if found else DEFAULT_PORT

    def _find(self, path: Path) -> Path:
        return next( (item for item in path.parents if (item / PROJECT_FILE).is_file()), None )

    def _get_version(self) -> tuple[int, int]:
        """ Of the editor that saved it last. """
        if not self.folder: return (0, 0)

        found = VERSION_PATTERN.search( self._read(self.folder / PROJECT_FILE) )
        # Note: Godot 3 doesn't tell.
        return ( int( found.group(1) ), int( found.group(2) ) ) if found else (3, 0)

    def _read(self, path: Path) -> str:
        try:
            return path.read_text(errors = "replace")
        except OSError:
            return ""
