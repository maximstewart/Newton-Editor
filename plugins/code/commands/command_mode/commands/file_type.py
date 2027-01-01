# Python imports

# Lib imports

# Application imports
from core.widgets.code.file_types import FileTypes

from ..dto import ModeRequest



AUTO: str = "auto"



class FileType:
    """ Sets what a file is in, for when that isn't detected. It's kept until it's closed. """

    def __init__(self):
        super(FileType, self).__init__()

        self._types: FileTypes = FileTypes()


    def get_values(self) -> list[tuple[str, str]]:
        return [ (AUTO, "Detects it"), *self._types.get_all() ]

    def run(self, request: ModeRequest):
        text = request.args.strip()
        if not text:
            self._show(request, "It's")
            return

        language_id = "" if text == AUTO else self._types.find(text)
        if not language_id and not text == AUTO:
            request.fail(f"Unknown type: {text}. The popup lists them after 'filetype '")
            return

        request.view.command.exec_with_args("set_file_type", request.view, language_id)
        self._show(request, "It's now")

    def _show(self, request: ModeRequest, start: str):
        file     = request.view.command.get_file(request.view)
        language = file.buffer.get_language()
        name     = f"{language.get_id()} ({language.get_name()})" if language else "plain text"
        source   = "set by hand" if file.language_id else "detected"

        request.show(f"{start} {name}, {source}")
