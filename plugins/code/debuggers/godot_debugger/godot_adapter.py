# Python imports

# Lib imports

# Application imports
from .godot_project import GodotProject



# Note: Earlier ones ignore what else than the main scene they are asked for.
SCENES_VERSION: tuple[int, int] = (4, 6)



class GodotAdapter:
    """
        Debugs GDScript with the server in Godot's editor. The editor is also what
        runs the game, so it needs to be open.
    """

    has_earlier_runs: bool = True
    has_late_answers: bool = True
    # Note: These don't even get an answer, though it claims to have the first.
    unsupported: list[str] = ["supportsSetVariable", "stepOut"]

    def get_default_config(self, file, root: str) -> dict:
        project = GodotProject(file.fpath)
        if not project.is_found(): return { "error": "This file isn't in a Godot project" }

        return { "program": project.get_file(), "folder": str(project.folder) }

    def get_server(self, config) -> dict:
        project = GodotProject(config.program)
        error   = self._get_error(project, config)
        if error: return { "error": error }

        port = project.get_port()
        return {
            "host": "127.0.0.1",
            "port": port,
            "help": f"Open '{project.folder.name}' in Godot's editor first (nothing is on port {port})"
        }

    def get_launch_arguments(self, config) -> dict:
        project = GodotProject(config.program)

        return {
            "project":  str(project.folder),
            "scene":    project.get_scene(config.program),
            "playArgs": config.arguments,
            "platform": "host",
            "noDebug":  False
        }

    def adapt_variable(self, variable: dict) -> dict:
        # Note: What loops keep for themselves.
        if variable["name"].startswith("@"): return None

        value = variable.get("value", "")
        if value == "<null>": value = "null"
        # Note: The number is a different one each time.
        if value.startswith("<EncodedObjectAsID"): value = "Object"

        return { **variable, "value": value }

    def describe_end(self, exit_code: int) -> str:
        # Note: It's always told to be 0.
        return "Ended"

    def _get_error(self, project: GodotProject, config) -> str:
        if not project.is_found():   return f"'{config.program}' isn't in a Godot project"
        if project.version < (4, 0): return "Only projects of Godot 4 can be debugged"
        if config.environment:       return "Godot can't be given an environment"

        is_main = project.get_scene(config.program) == "main"
        if project.version >= SCENES_VERSION or ( is_main and not config.arguments ): return ""

        return "Before Godot 4.6, only the main scene can be started, without arguments"
