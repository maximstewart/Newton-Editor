# Python imports
from pathlib import Path

# Lib imports

# Application imports



# Note: '.git' is a file in submodules and worktrees.
MARKERS: list[str] = [".git", "project.godot"]



class ProjectRoot:
    """ Remembers the folder to search in, as unsaved files don't have one. """

    def __init__(self):
        super(ProjectRoot, self).__init__()

        self._root: str = ""


    def get(self, file) -> str:
        """ Returns an empty text if there was no saved file yet. """
        if file and not file.fpath == "buffer":
            self._root = self._find( Path(file.fpath).parent )

        return self._root

    def _find(self, folder: Path) -> str:
        for path in [folder, *folder.parents]:
            if any( (path / name).exists() for name in MARKERS ): return str(path)

        return str(folder)
