# Python imports
import os
import shlex

# Lib imports

# Application imports
from ..dto import Adapter, Configuration, RunConfig



class LaunchOptions:
    """ Works out how to start a program. Raises a ValueError that tells what's wrong. """

    def __init__(self):
        super(LaunchOptions, self).__init__()

        self._adapters: dict[str, Adapter] = {}


    def set_adapters(self, adapters: dict[str, Adapter]):
        self._adapters = adapters

    def get_adapter(self, file) -> Adapter:
        """ Returns None if there's none for its language. """
        return next(
            ( adapter for adapter in self._adapters.values() if file.ftype in adapter.file_types ),
            None
        )

    def for_file(self, file, root: str) -> tuple[Adapter, RunConfig]:
        if not file:               raise ValueError("No file is open")
        if file.fpath == "buffer": raise ValueError("Save the file first")

        adapter = self.get_adapter(file)
        if not adapter: raise ValueError(f"No debugger is loaded for '{file.ftype}'")

        options = adapter.handler.get_default_config(file, root)
        if options.get("error"): raise ValueError( options["error"] )

        return adapter, RunConfig(name = file.fname, **options)

    def for_configuration(
        self, configuration: Configuration, root: str
    ) -> tuple[Adapter, RunConfig]:
        adapter = self._adapters.get(configuration.adapter)

        if not adapter:
            raise ValueError(f"No debugger is loaded for '{configuration.adapter}'")
        if configuration.address.strip():
            return adapter, self._for_address(configuration, adapter, root)
        if not configuration.program.strip():
            raise ValueError(f"'{configuration.name}' has no program")

        folder = self._to_path(configuration.folder, root)
        if not os.path.isdir(folder): raise ValueError(f"There is no folder '{folder}'")

        program = self._to_path(configuration.program, root)
        # Note: The build command could be what makes it.
        if not configuration.build.strip() and not os.path.exists(program):
            raise ValueError(f"There is no '{program}'")

        return adapter, RunConfig(
            name        = configuration.name,
            program     = program,
            arguments   = self._to_arguments(configuration.arguments),
            folder      = folder,
            environment = self._to_environment(configuration.environment),
            build       = configuration.build.strip()
        )

    def _for_address(
        self, configuration: Configuration, adapter: Adapter, root: str
    ) -> RunConfig:
        if not adapter.get("get_attach_arguments", None):
            raise ValueError(f"Can't attach to programs in {adapter.title}")

        host, port = self._to_address(configuration.address)
        return RunConfig(name = configuration.name, folder = root, host = host, port = port)

    def _to_address(self, text: str) -> tuple[str, int]:
        """ The host can be left out. """
        host, _, port = text.strip().rpartition(":")
        is_valid      = port.isascii() and port.isdigit() and 0 < int(port) < 65536
        if not is_valid:
            raise ValueError(f"The address needs a port, such as 'localhost:5678', not '{text}'")

        # Note: IPv6 addresses are in brackets, to tell them from the port.
        return host.strip("[]") or "localhost", int(port)

    def _to_path(self, text: str, root: str) -> str:
        # Note: Stays as is if it's a full path.
        return os.path.normpath( os.path.join( root, os.path.expanduser( text.strip() ) ) )

    def _to_arguments(self, text: str) -> list[str]:
        try:
            return shlex.split(text)
        except ValueError as e:
            raise ValueError(f"The arguments aren't valid: {e}")

    def _to_environment(self, text: str) -> dict[str, str]:
        environment = {}

        for line in filter( None, map(str.strip, text.splitlines()) ):
            name, separator, value = line.partition("=")
            if not separator or not name.strip():
                raise ValueError(f"The environment needs NAME=value, not '{line}'")

            environment[ name.strip() ] = value.strip()

        return environment
