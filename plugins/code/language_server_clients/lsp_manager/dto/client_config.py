# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class ClientConfig:
    """ What is needed to create a language client. """
    lang_id: str        = ""
    workspace_path: str = ""
    init_opts: dict     = field(default_factory = lambda: {})
    address: str        = "127.0.0.1"
    port: int           = 9999

    def get_socket(self) -> str:
        return f"ws://{self.address}:{self.port}/{self.lang_id}?workspace={self.workspace_path}"
