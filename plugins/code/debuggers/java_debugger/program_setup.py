# Python imports
import json
from pathlib import Path

# Lib imports

# Application imports
from .java_program import JavaProgram
from .language_server import LanguageServer



FAILED_BUILD: int = 0
SETTINGS: dict    = {
    # Note: It fails without one.
    "logLevel":             "WARNING",
    "showToString":         True,
    "showLogicalStructure": True,
    "exceptionFilters":     {
        # Note: Java itself looks for classes that don't exist, on every start.
        "skipClasses": [
            "jdk.internal.loader.*", "java.lang.ClassLoader", "java.net.URLClassLoader"
        ]
    }
}



class ProgramSetup:
    """ Has the language server build a program, and start a debug server for it. """

    def __init__(self, server: LanguageServer, path: str):
        super(ProgramSetup, self).__init__()

        self._server: LanguageServer = server
        self._path: str              = path
        self._program: JavaProgram   = JavaProgram()
        self._on_done: callable      = None


    def set_callback(self, on_done: callable):
        """ Gets the JavaProgram, and an error or an empty text. """
        self._on_done = on_done

    def start(self):
        self._ask( "resolveMainMethod", [ Path(self._path).as_uri() ], self._on_main )

    def _on_main(self, found: list[dict]):
        if not found:
            self._fail(f"There's no main method in '{Path(self._path).name}'")
            return

        self._program.main_class   = found[0]["mainClass"]
        self._program.project_name = found[0].get("projectName") or ""

        self._ask(
            "buildWorkspace",
            [ json.dumps({
                "mainClass":   self._program.main_class,
                "projectName": self._program.project_name,
                "filePath":    self._path,
                "isFullBuild": False
            }) ],
            self._on_built
        )

    def _on_built(self, status: int):
        # Note: Errors in other files don't matter, and Java tells about those in ours.
        if status == FAILED_BUILD:
            self._fail("The language server couldn't build the project")
            return

        self._ask(
            "resolveClasspath",
            [ self._program.main_class, self._program.project_name ],
            self._on_paths
        )

    def _on_paths(self, paths: list[list[str]]):
        if not paths or not any(paths):
            self._fail(f"The Java client doesn't have '{Path(self._path).name}' in a project")
            return

        self._program.module_paths, self._program.class_paths = paths
        self._ask( "updateDebugSettings", [ json.dumps(SETTINGS) ], self._on_settings )

    def _on_settings(self, result: any):
        self._ask("startDebugSession", [], self._on_started)

    def _on_started(self, port: int):
        self._program.port = port
        self._on_done(self._program, "")

    def _ask(self, command: str, arguments: list, on_result: callable):
        def on_done(result: any, error: str):
            self._fail(error) if error else on_result(result)

        self._server.run(f"vscode.java.{command}", arguments, on_done)

    def _fail(self, error: str):
        self._on_done(None, error)
