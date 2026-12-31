# Python imports
import os

# Lib imports

# Application imports



class PathCompleter:
    """ Completes a path that's being typed, as shells do. """

    def complete(self, path: str, root: str) -> tuple[str, list[str]]:
        """
            Returns the path up to where the names it could be differ, and the names.
            Relative ones start at 'root'.
        """
        folder, start = os.path.split(path)
        names         = self._get_names( os.path.join(root, os.path.expanduser(folder)), start )
        # Note: Keeps the folder as it was typed, such as with a '~'.
        typed         = path[:len(path) - len(start)]

        return typed + os.path.commonprefix(names) if names else path, names

    def _get_names(self, folder: str, start: str) -> list[str]:
        try:
            with os.scandir(folder or ".") as entries:
                return sorted(
                    entry.name + ("/" if entry.is_dir() else "") for entry in entries
                    if entry.name.startswith(start)
                    and (start or not entry.name.startswith("."))
                )
        except OSError:
            return []
