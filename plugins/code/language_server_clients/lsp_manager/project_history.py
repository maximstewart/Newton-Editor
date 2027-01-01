# Python imports
import json
import os
from dataclasses import asdict

# Lib imports

# Application imports
from .dto import Project



class ProjectHistory:
    """ The projects of each language's client, latest first. """

    def __init__(self):
        super(ProjectHistory, self).__init__()

        self._projects: dict[str, list[Project]] = {}
        self._save_path: str                     = os.path.join(
            settings_manager.path_manager.get_home_config_path(), "lsp_manager.json"
        )

        self._load()


    def get(self, lang_id: str) -> list[Project]:
        return list( self._projects.get(lang_id, []) )

    def has(self, lang_id: str, path: str) -> bool:
        return any( project.path == path for project in self.get(lang_id) )

    def add(self, lang_id: str, project: Project):
        self._projects[lang_id] = [ project, *self._get_others(lang_id, project.path) ]
        self._save()

    def remove(self, lang_id: str, path: str):
        self._projects[lang_id] = self._get_others(lang_id, path)
        self._save()

    def _get_others(self, lang_id: str, path: str) -> list[Project]:
        return [ project for project in self.get(lang_id) if not project.path == path ]

    def _load(self):
        try:
            with open(self._save_path) as file:
                data = json.load(file)

            self._projects = {
                lang_id: [ Project(**project) for project in projects ]
                for lang_id, projects in data.items()
            }
        except FileNotFoundError:
            ...
        except (OSError, ValueError, TypeError, AttributeError) as e:
            logger.warning(f"LSP Manager: Couldn't load '{self._save_path}': {repr(e)}")

    def _save(self):
        # Note: Replaced in one go, so that a crash can't leave half a file.
        temp_path = f"{self._save_path}.tmp"
        data      = {
            lang_id: [ asdict(project) for project in projects ]
            for lang_id, projects in self._projects.items()
        }

        try:
            with open(temp_path, "w") as file:
                json.dump(data, file, indent = 4)

            os.replace(temp_path, self._save_path)
        except OSError as e:
            logger.warning(f"LSP Manager: Couldn't save '{self._save_path}': {repr(e)}")
