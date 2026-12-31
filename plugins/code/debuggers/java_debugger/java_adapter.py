# Python imports
import os
import shlex
from pathlib import Path

# Lib imports

# Application imports
from .container import Container
from .java_program import JavaProgram
from .junit import has_tests
from .language_server import NO_CLIENT, LanguageServer
from .program_setup import ProgramSetup



# Note: In milliseconds.
ATTACH_TIMEOUT: int = 5000
# Note: How the server starts code that it had no source of.
DECOMPILED: str     = "// Source code is decompiled"
RELAY: str          = Path(__file__).with_name("relay.py").read_text()
# Note: Stepping into the code of Java or JUnit is rarely of interest.
SKIPPED: list[str]  = [
    "java.*", "javax.*", "jdk.*", "sun.*", "com.sun.*",
    "org.junit.*", "junit.*", "org.opentest4j.*", "org.hamcrest.*"
]



class JavaAdapter:
    """
        Debugs Java with java-debug, which is a part of the language server. The
        program runs where that is, such as in the container of Newton-LSP.
    """

    attach_help: str = (
        "Start the program with: java -agentlib:jdwp="
        "transport=dt_socket,server=y,suspend=n,address=localhost:5005 ..."
    )

    def __init__(self):
        super(JavaAdapter, self).__init__()

        self._server: LanguageServer = LanguageServer()
        self._container: Container   = Container()
        self._program: JavaProgram   = None
        self._mark: str              = ""
        # Note: What was asked for last. An earlier one can still get answers.
        self._config                 = None


    def set_event_hub(self, emit_to: callable):
        self._server.set_event_hub(emit_to)

    def get_default_config(self, file, root: str) -> dict:
        client = self._server.get_client()
        if not client: return { "error": NO_CLIENT }

        return { "program": file.fpath, "folder": client.workspace_path }

    def get_line_action(self, file) -> str:
        text = file.buffer.get_text( *file.buffer.get_bounds(), True )
        return "Debug Test Here" if has_tests(text) else ""

    def prepare(self, config, on_done: callable):
        self._config = config
        self._mark   = ""
        client       = self._server.get_client()
        error        = self._get_problem(config, client)
        if error:
            on_done(error)
            return

        def on_found(error: str):
            if not self._config is config: return

            if error:
                on_done(error)
                return

            setup = ProgramSetup(self._server, config)
            setup.set_callback(on_started)
            setup.start()

        def on_started(program: JavaProgram, error: str):
            if not self._config is config: return

            self._program = program
            on_done(error)

        path = client.workspace_path if config.is_attached() else config.program
        self._container.find(client.port, path, on_found)

    def get_server(self, config) -> dict:
        end = "disconnect" if config.is_attached() else "terminate"

        return {
            "command": self._container.wrap(
                [ "python3", "-c", RELAY, str(self._program.port), end ]
            )
        }

    def get_attach_arguments(self, config) -> dict:
        return {
            "hostName":    self._container.get_host(config.host, config.port),
            "port":        config.port,
            "timeout":     ATTACH_TIMEOUT,
            "stepFilters": { "skipClasses": SKIPPED }
        }

    def get_launch_arguments(self, config) -> dict:
        return {
            "mainClass":   self._program.main_class,
            "projectName": self._program.project_name,
            "modulePaths": self._program.module_paths,
            "classPaths":  self._program.class_paths,
            "args":        shlex.join( self._program.arguments + config.arguments ),
            "cwd":         config.folder,
            "env":         config.environment,
            "console":     "integratedTerminal",
            "stepFilters": { "skipClasses": SKIPPED }
        }

    def get_source(self, address: str, on_done: callable):
        self._server.get_source(address, on_done)

    def has_same_lines(self, text: str) -> bool:
        return not text.startswith(DECOMPILED)

    def adapt_command(self, command: dict) -> dict:
        # Note: Has the address of the debugger, which no other program has.
        self._mark = next( (text for text in command["args"] if "jdwp" in text), "" )

        return self._container.wrap_program(command)

    def end_program(self):
        if self._mark: self._container.end_program(self._mark)

    def describe_end(self, exit_code: int) -> str:
        # Note: It's told to be 0, even if the program failed.
        return "Ended"

    def _get_problem(self, config, client) -> str:
        if not client:                           return NO_CLIENT
        if config.is_attached():                 return ""
        if not config.program.endswith(".java"): return "Pick the '.java' file with the main method"

        workspace = os.path.realpath(client.workspace_path)
        if not os.path.realpath(config.program).startswith(f"{workspace}{os.sep}"):
            return f"The Java client runs for another folder: {client.workspace_path}"

        return ""
