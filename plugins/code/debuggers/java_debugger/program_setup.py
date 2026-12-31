# Python imports
import json
from pathlib import Path

# Lib imports

# Application imports
from . import junit
from .java_program import JavaProgram
from .language_server import LanguageServer
from .test_finder import TestFinder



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

    def __init__(self, server: LanguageServer, config):
        super(ProgramSetup, self).__init__()

        self._server: LanguageServer = server
        self._path: str              = config.program
        self._line: int              = config.line
        self._is_attached: bool      = config.is_attached()
        # Note: The path of its jar, if it's about tests.
        self._junit: str             = ""
        self._program: JavaProgram   = JavaProgram()
        self._on_done: callable      = None


    def set_callback(self, on_done: callable):
        """ Gets the JavaProgram, and an error or an empty text. """
        self._on_done = on_done

    def start(self):
        if self._is_attached:
            # Note: It's built already.
            self._update_settings()
            return

        self._ask( "resolveMainMethod", [ Path(self._path).as_uri() ], self._on_main )

    def _on_main(self, found: list[dict]):
        if found and self._line is None:
            self._program.main_class   = found[0]["mainClass"]
            self._program.project_name = found[0].get("projectName") or ""
            self._build()
            return

        if not junit.has_tests( Path(self._path).read_text(errors = "replace") ):
            self._fail(f"There's no main method or JUnit test in '{Path(self._path).name}'")
            return

        client      = self._server.get_client()
        self._junit = junit.find_jar( client.init_opts.get("bundles") or [] ) if client else ""
        if not self._junit:
            self._fail(f"Tests need the '{junit.JAR}' jar, next to the debugger's")
            return

        self._server.get_symbols(self._path, self._on_symbols)

    def _on_symbols(self, symbols: list[dict], error: str):
        if error:
            self._fail(error)
            return

        finder          = TestFinder(self._path, symbols or [])
        classes, method = finder.find(self._line)
        if not classes:
            self._fail(f"There's no class in '{Path(self._path).name}'")
            return

        self._program.main_class = finder.get_class_name(classes)
        self._program.arguments  = junit.get_arguments(self._program.main_class, method)

        place = classes[-1]["selectionRange"]["start"]
        self._ask(
            "resolveElementAtSelection",
            [ Path(self._path).as_uri(), place["line"], place["character"] ],
            self._on_class
        )

    def _on_class(self, found: dict):
        self._program.project_name = (found or {}).get("projectName") or ""
        self._build()

    def _build(self):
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

        # Note: The classes of tests are left out if it doesn't recognize the main class.
        scope = "test" if self._junit else "auto"
        self._ask(
            "resolveClasspath",
            [ self._program.main_class, self._program.project_name, scope ],
            self._on_paths
        )

    def _on_paths(self, paths: list[list[str]]):
        if not paths or not any(paths):
            self._fail(f"The Java client doesn't have '{Path(self._path).name}' in a project")
            return

        self._program.module_paths, self._program.class_paths = paths
        if self._junit: self._add_junit()

        self._update_settings()

    def _update_settings(self):
        self._ask( "updateDebugSettings", [ self._get_settings() ], self._on_settings )

    def _get_settings(self) -> str:
        if not self._junit: return json.dumps(SETTINGS)

        filters = { **SETTINGS["exceptionFilters"], "exceptionTypes": junit.EXCEPTIONS }
        return json.dumps({ **SETTINGS, "exceptionFilters": filters })

    def _add_junit(self):
        """ It comes first, as parts of it don't work with those of other versions. """
        self._program.main_class   = junit.MAIN_CLASS
        self._program.class_paths  = [
            self._junit, *self._program.module_paths, *self._program.class_paths
        ]
        self._program.module_paths = []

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
