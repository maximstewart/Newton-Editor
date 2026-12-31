# Python imports

# Lib imports

# Application imports
from ..dto import Feature, PositionQuery



class PositionRequest:
    """ Base for commands that ask the server about what is under the cursor. """

    name: str                = ""
    binding: str | list[str] = ""
    method: str              = ""
    feature: Feature         = None

    def __init__(self, lsp_manager):
        super(PositionRequest, self).__init__()

        self.lsp_manager = lsp_manager


    def execute(self, view: any, *args, **kwargs):
        logger.debug(f"Command: {self.name}")

        file = view.command.get_file(view)
        if not file: return

        buffer = file.buffer
        itr    = buffer.get_iter_at_mark( buffer.get_insert() )

        self.lsp_manager.request(
            PositionQuery(
                method  = self.method,
                file    = file,
                line    = itr.get_line(),
                column  = itr.get_line_offset(),
                feature = self.feature
            )
        )



class Definition(PositionRequest):
    name: str    = "lsp_definition"
    binding: str = "<Control>g"
    method: str  = "_lsp_definition"



class References(PositionRequest):
    name: str          = "lsp_references"
    # Note: Has no key, but is ':references' in command mode.
    binding: list[str] = []
    method: str        = "_lsp_references"
    feature: Feature   = Feature(
        name       = "references",
        capability = "referencesProvider",
        method     = "textDocument/references"
    )



class Implementation(PositionRequest):
    name: str        = "lsp_implementation"
    binding: str     = "<Shift><Control>i"
    method: str      = "_lsp_implementation"
    feature: Feature = Feature(
        name       = "implementations",
        capability = "implementationProvider",
        method     = "textDocument/implementation"
    )
