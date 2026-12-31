# Python imports
import os
import subprocess

# Lib imports

# Application imports



CHECK_TIMEOUT: int = 5
VENVS: list[str]   = [".venv", "venv"]
HAS_DEBUGPY: str   = "import importlib.util, sys; sys.exit( not importlib.util.find_spec('debugpy') )"



class PythonAdapter:
    """ Debugs Python with debugpy, which can use another Python for the program. """

    attach_help: str = \
        "Start the program with: python3 -m debugpy --listen 5678 program.py"

    def get_default_config(self, file, root: str) -> dict:
        return { "program": file.fpath, "folder": os.path.dirname(file.fpath) }

    def get_server(self, config) -> dict:
        if config.is_attached():
            # Note: The program runs a server itself.
            return {
                "host": config.host,
                "port": config.port,
                "help": f"Nothing answers at '{config.host}:{config.port}'. {self.attach_help}"
            }

        if not self._has_debugpy():
            return { "error": "debugpy is missing. Install it with: sudo pacman -S python-debugpy" }

        return { "command": ["python3", "-m", "debugpy.adapter"] }

    def get_attach_arguments(self, config) -> dict:
        # Note: The program has a terminal of its own, so ours only gets a copy.
        return { **self._get_options(), "redirectOutput": True }

    def get_launch_arguments(self, config) -> dict:
        return {
            **self._get_options(),
            "program":    config.program,
            "args":       config.arguments,
            "cwd":        config.folder,
            "env":        config.environment,
            "python":     [ self._get_python(config.folder) ],
            "console":    "integratedTerminal"
        }

    def _get_options(self) -> dict:
        return {
            "justMyCode": True,
            # Note: What Python adds to every object is rarely of interest.
            "variablePresentation": { "special": "hide", "function": "hide" },
            # Note: Each would need a session of its own.
            "subProcess": False
        }

    def _has_debugpy(self) -> bool:
        try:
            result = subprocess.run(["python3", "-c", HAS_DEBUGPY], timeout = CHECK_TIMEOUT)
            return result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def _get_python(self, folder: str) -> str:
        """ Returns the one of the closest virtual environment, if there is one. """
        while True:
            for name in VENVS:
                path = os.path.join(folder, name, "bin", "python")
                if os.path.isfile(path): return path

            parent = os.path.dirname(folder)
            if parent == folder: return "python3"

            folder = parent
