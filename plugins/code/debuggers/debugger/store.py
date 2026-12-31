# Python imports
import json
import os

# Lib imports

# Application imports



class Store:
    """ Keeps what must still be there after a restart. """

    def __init__(self):
        super(Store, self).__init__()

        self.data: dict      = {}
        self._save_path: str = os.path.join(
            settings_manager.path_manager.get_home_config_path(), "debugger.json"
        )


    def load(self):
        try:
            with open(self._save_path) as file:
                data = json.load(file)

            if isinstance(data, dict): self.data = data
        except FileNotFoundError:
            ...
        except (OSError, ValueError) as e:
            logger.warning(f"Debugger: Couldn't load '{self._save_path}': {repr(e)}")

    def save(self, name: str, value: any):
        if self.data.get(name) == value: return

        self.data[name] = value
        # Note: Replaced in one go, so that a crash can't leave half a file.
        temp_path       = f"{self._save_path}.tmp"

        try:
            with open(temp_path, "w") as file:
                json.dump(self.data, file, indent = 4)

            os.replace(temp_path, self._save_path)
        except OSError as e:
            logger.warning(f"Debugger: Couldn't save '{self._save_path}': {repr(e)}")
