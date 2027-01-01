# Python imports
import json
import os

from pathlib import Path

# Lib imports

# Application imports
from .dto import Theme



THEMES_PATH: Path = Path(__file__).resolve().parent / "themes"
DEFAULT: str      = "one-dark"



class Themes:
    """ Reads the themes that come with the plugin, and remembers the picked one. """

    def __init__(self):
        super(Themes, self).__init__()

        self.picked: Theme             = None
        self.is_on: bool               = True

        self._themes: dict[str, Theme] = {}
        self._save_path: str           = os.path.join(
            settings_manager.path_manager.get_home_config_path(), "syntax_theme.json"
        )


    def load(self):
        for path in sorted( THEMES_PATH.glob("*.json") ):
            try:
                data = json.loads( path.read_text() )
                self._themes[path.stem] = Theme(path.stem, **data)
            except (OSError, ValueError, TypeError) as e:
                logger.warning(f"Syntax Theme: Couldn't load '{path}': {repr(e)}")

        self._load_picked()

    def get_all(self) -> list[Theme]:
        return list( self._themes.values() )

    def find(self, text: str) -> Theme:
        """ By its id or name. Returns None if there is no such theme. """
        text = text.strip().lower()
        for theme in self._themes.values():
            if text in [ theme.theme_id, theme.name.lower() ]: return theme

        return None

    def _load_picked(self):
        name = DEFAULT

        try:
            with open(self._save_path) as file:
                data = json.load(file)

            name       = data["theme"]
            self.is_on = not data.get("is_on") is False
        except FileNotFoundError:
            ...
        except (OSError, ValueError, TypeError, KeyError) as e:
            logger.warning(f"Syntax Theme: Couldn't load '{self._save_path}': {repr(e)}")

        self.picked = self.find( str(name) ) or self.find(DEFAULT)

    def pick(self, theme: Theme, is_on: bool = True):
        self.picked = theme
        self.is_on  = is_on

        # Note: Replaced in one go, so that a crash can't leave half a file.
        temp_path = f"{self._save_path}.tmp"

        try:
            with open(temp_path, "w") as file:
                json.dump({ "theme": theme.theme_id, "is_on": is_on }, file, indent = 4)

            os.replace(temp_path, self._save_path)
        except OSError as e:
            logger.warning(f"Syntax Theme: Couldn't save '{self._save_path}': {repr(e)}")
