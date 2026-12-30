# Python imports
import json
import os

# Lib imports

# Application imports



HISTORY_SIZE: int = 30



class FileHistory:
    """ Remembers closed files, also after a restart. """

    def __init__(self):
        super(FileHistory, self).__init__()

        self._paths: list[str] = []
        self._save_path: str   = os.path.join(
            settings_manager.path_manager.get_home_config_path(), "file_history.json"
        )


    def load(self):
        try:
            with open(self._save_path) as file:
                paths = json.load(file)

            self._paths = [ path for path in paths if isinstance(path, str) ]
        except FileNotFoundError:
            ...
        except (OSError, ValueError, TypeError) as e:
            logger.warning(f"File History: Couldn't load '{self._save_path}': {repr(e)}")

    def add(self, path: str):
        """ A file that was closed before moves to the end. """
        paths       = [ _path for _path in self._paths if not _path == path ]
        self._paths = [ *paths, path ][-HISTORY_SIZE:]
        self._save()

    def remove(self, path: str):
        self._paths = [ _path for _path in self._paths if not _path == path ]
        self._save()

    def pop(self) -> str:
        """ Returns the last closed file that still exists, or an empty text. """
        paths = self.get_all()
        if not paths: return ""

        self.remove(paths[0])
        return paths[0]

    def get_all(self) -> list[str]:
        """ Newest first, without those that don't exist anymore. """
        return [ path for path in reversed(self._paths) if os.path.isfile(path) ]

    def _save(self):
        # Note: Replaced in one go, so that a crash can't leave half a file.
        temp_path = f"{self._save_path}.tmp"

        try:
            with open(temp_path, "w") as file:
                json.dump(self._paths, file, indent = 4)

            os.replace(temp_path, self._save_path)
        except OSError as e:
            logger.warning(f"File History: Couldn't save '{self._save_path}': {repr(e)}")
