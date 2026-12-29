# Python imports

# Lib imports

# Application imports



class PositionRequest:
    """ Base for commands that ask the server about what is under the cursor. """

    name: str    = ""
    binding: str = ""
    method: str  = ""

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
            self.method, file, itr.get_line(), itr.get_line_offset()
        )



class Definition(PositionRequest):
    name: str    = "lsp_definition"
    binding: str = "<Control>g"
    method: str  = "_lsp_definition"



class References(PositionRequest):
    name: str    = "lsp_references"
    binding: str = "<Control>i"
    method: str  = "_lsp_references"



class Implementation(PositionRequest):
    name: str    = "lsp_implementation"
    binding: str = "<Shift><Control>i"
    method: str  = "_lsp_implementation"
