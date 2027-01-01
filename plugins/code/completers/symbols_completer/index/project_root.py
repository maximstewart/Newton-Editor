# Python imports
from pathlib import Path

# Lib imports

# Application imports



# Note: '.git' is a file in submodules and worktrees.
MARKERS: tuple[str, ...] = (
    ".git", "project.godot", "pom.xml", "build.gradle", "pyproject.toml", "setup.py"
)



class ProjectRoot:
    def find(self, path: str) -> tuple[str, bool]:
        """ Returns the folder, and if it's really a project's. """
        folder  = Path(path).parent
        folders = [folder, *folder.parents]

        for marker in MARKERS:
            for item in folders:
                if (item / marker).exists(): return str(item), True

        return str(folder), False
