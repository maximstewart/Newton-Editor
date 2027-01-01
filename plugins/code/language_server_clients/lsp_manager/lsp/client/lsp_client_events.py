# Python imports
import os
from copy import deepcopy

# Lib imports

# Application imports
from ..config import get_file_uri
from ..dto.code.lsp.lsp_messages import get_message_obj
from ..dto.code.lsp.lsp_messages import cancel_notification
from ..dto.code.lsp.lsp_messages import didopen_notification
from ..dto.code.lsp.lsp_messages import didsave_notification
from ..dto.code.lsp.lsp_messages import didclose_notification
from ..dto.code.lsp.lsp_messages import didchange_notification
from ..dto.code.lsp.lsp_messages import didchange_notification_range
from ..dto.code.lsp.lsp_messages import completion_request
from ..dto.code.lsp.lsp_messages import definition_request
from ..dto.code.lsp.lsp_messages import implementation_request
from ..dto.code.lsp.lsp_messages import references_request
from ..dto.code.lsp.lsp_messages import symbols_request
from ..dto.code.lsp.lsp_messages import shutdown_request
from ..dto.code.lsp.lsp_messages import exit_request



class LSPClientEvents:
    def send_initialize_message(self):
        folder_name   = os.path.basename(self._workspace_path)
        workspace_uri = get_file_uri(self._workspace_path)

        self._init_params["processId"]        = None
        self._init_params["rootPath"]         = self._workspace_path
        self._init_params["rootUri"]          = workspace_uri
        self._init_params["workspaceFolders"] = [
            {
                "name": folder_name,
                "uri": workspace_uri
            }
        ]

        self._init_params["initializationOptions"] = self._init_opts
        self.send_request("initialize", self._init_params)

    def send_initialized_notification(self):
        self.send_notification("initialized")

    def send_shutdown_request(self):
        self.send_request("shutdown")

    def send_exit_notification(self):
        self.send_notification("exit")

    def _lsp_did_open(self, data: dict):
        method  = "textDocument/didOpen"
        params  = deepcopy(didopen_notification["params"])
        version = 1
        self.doc_vers[ data["uri"] ] = version

        params["textDocument"]["uri"]        = data["uri"]
        params["textDocument"]["languageId"] = data["language_id"]
        params["textDocument"]["version"]    = version
        params["textDocument"]["text"]       = data["text"]

        self.send_notification( method, params )

    def _lsp_did_save(self, data: dict):
        method = "textDocument/didSave"
        params = deepcopy(didsave_notification["params"])

        params["textDocument"]["uri"] = data["uri"]
        params["text"]                = data["text"]

        self.send_notification( method, params )

    def _lsp_did_close(self, data: dict):
        method = "textDocument/didClose"
        params = deepcopy(didclose_notification["params"])

        params["textDocument"]["uri"] = data["uri"]

        self.send_notification( method, params )

    def _lsp_did_change(self, data: dict):
        method = "textDocument/didChange"
        params = deepcopy(didchange_notification["params"])

        params["textDocument"]["uri"]        = data["uri"]
        params["textDocument"]["languageId"] = data["language_id"]
        params["textDocument"]["version"]    = data["version"]

        contentChanges         = params["contentChanges"][0]
        contentChanges["text"] = data["text"]

        self.send_notification( method, params )

    def _lsp_did_change_range(self, data: dict):
        method = "textDocument/didChange"
        params = deepcopy(didchange_notification_range["params"])

        params["textDocument"]["uri"]        = data["uri"]
        params["textDocument"]["languageId"] = data["language_id"]
        params["textDocument"]["version"]    = data["version"]

        contentChanges         = params["contentChanges"][0]
        start                  = contentChanges["range"]["start"]
        end                    = contentChanges["range"]["end"]
        contentChanges["text"] = data["text"]
        start["line"]          = data["line"]
        start["character"]     = data["column"]
        end["line"]            = data["end_line"]
        end["character"]       = data["end_column"]

        self.send_notification( method, params )

    def _lsp_definition(self, data: dict):
        method = "textDocument/definition"
        params = deepcopy(definition_request["params"])

        params["textDocument"]["uri"]        = data["uri"]
        params["textDocument"]["languageId"] = data["language_id"]
        params["textDocument"]["version"]    = data["version"]
        params["position"]["line"]           = data["line"]
        params["position"]["character"]      = data["column"]

        self.send_request( method, params )

    def _lsp_implementation(self, data: dict):
        method = "textDocument/implementation"
        params = deepcopy(implementation_request["params"])

        params["textDocument"]["uri"]        = data["uri"]
        params["position"]["line"]           = data["line"]
        params["position"]["character"]      = data["column"]

        self.send_request( method, params )

    def _lsp_references(self, data: dict):
        method = "textDocument/references"
        params = deepcopy(references_request["params"])

        params["textDocument"]["uri"]        = data["uri"]
        params["textDocument"]["languageId"] = data["language_id"]
        params["textDocument"]["version"]    = data["version"]
        params["position"]["line"]           = data["line"]
        params["position"]["character"]      = data["column"]

        self.send_request( method, params )

    def _lsp_document_symbols(self, data: dict):
        method = "textDocument/documentSymbol"
        params = {
            "textDocument": {
                "uri": data["uri"]
            }
        }

        self.send_request( method, params )

    def _lsp_project_symbols(self, data: dict):
        self.send_request( "workspace/symbol", { "query": data["query"] } )

    def _lsp_cancel(self, message_id: int):
        method = "$/cancelRequest"
        params = deepcopy(cancel_notification["params"])

        params["id"] = message_id

        self.send_notification( method, params )

    def _lsp_completion(self, data: dict):
        method = "textDocument/completion"
        params = deepcopy(completion_request["params"])

        params["textDocument"]["uri"]        = data["uri"]
        params["position"]["line"]           = data["line"]
        params["position"]["character"]      = data["column"]
        params["context"]                    = data["context"]

        self.send_request( method, params )

    def _lsp_code_action(self, data: dict):
        method = "textDocument/codeAction"
        params = {
            "textDocument": {
                "uri": data["uri"]
            },
            "range": data["diagnostic"]["range"],
            "context": {
                "diagnostics": [ data["diagnostic"] ],
                "only": [ "quickfix" ]
            }
        }

        self.send_request( method, params )

    def _lsp_resolve_code_action(self, code_action: dict):
        self.send_request( "codeAction/resolve", code_action )

    def _lsp_did_change_watched_files(self, changes: list[dict]):
        method = "workspace/didChangeWatchedFiles"
        params = {
            "changes": changes
        }

        self.send_notification( method, params )

    def _lsp_execute_command(self, command: dict):
        method = "workspace/executeCommand"
        params = {
            "command":   command["command"],
            "arguments": command.get("arguments") or []
        }

        self.send_request( method, params )

    def _lsp_java_class_file_contents(self, uri: str):
        method = "java/classFileContents"
        params = {
            "uri": uri
        }

        self.send_request( method, params )
