# Python imports

# Lib imports

# Application imports
from lsp_manager.lsp.client.lsp_client import LSPClient

from .editor_socket import EditorSocket



class GodotClient(LSPClient):
    """ Uses the Godot editor directly if it has the project open. """

    def _create_websocket(self) -> EditorSocket:
        return EditorSocket(self._workspace_path)
