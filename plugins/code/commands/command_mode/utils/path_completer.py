# Python imports
import os

# Lib imports

# Application imports



MAX_NAMES: int = 200



class PathCompleter:
    """ Finds what's in a folder, for a name that's being typed. """

    def get_names(self, folder: str, start: str) -> tuple[list[str], int]:
        """
            Returns the first names, and how many there are. Folders end with a '/'.
            Hidden ones are only there if 'start' has the '.'.
        """
        try:
            with os.scandir(folder) as entries:
                found = [ entry for entry in entries if self._is_match(entry.name, start) ]
        except (OSError, ValueError):
            return [], 0

        found.sort(key = lambda entry: entry.name)
        # Note: Done after, as finding out can take a look at the disk for each.
        names = [
            f"{entry.name}/" if self._is_folder(entry) else entry.name
            for entry in found[:MAX_NAMES]
        ]

        return names, len(found)

    def _is_match(self, name: str, start: str) -> bool:
        if not name.startswith(start) or not start and name.startswith("."): return False
        # Note: The line can't have others, such as with a line end in them.
        return name.isprintable()

    def _is_folder(self, entry) -> bool:
        try:
            return entry.is_dir()
        except OSError:
            return False
