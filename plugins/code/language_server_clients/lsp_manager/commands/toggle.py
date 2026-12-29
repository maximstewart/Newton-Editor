# Python imports

# Lib imports

# Application imports



class Toggle:
    name: str    = "lsp_manager_toggle"
    binding: str = "<Shift><Control>l"

    def __init__(self, lsp_manager):
        super(Toggle, self).__init__()

        self.lsp_manager = lsp_manager


    def execute(self, view: any, *args, **kwargs):
        logger.debug("Command: LSP Manager Toggle")

        dialog = self.lsp_manager.dialog
        dialog.hide() if dialog.is_visible() else dialog.show()
