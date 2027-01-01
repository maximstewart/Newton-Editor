"""
    Symbols Completer Readers Package
"""

from .reader import Reader, ReaderException
from .gdscript_reader import GDScriptReader
from .java_reader import JavaReader
from .python_reader import PythonReader



# Note: By the type that files have in the editor.
READERS: dict[str, type[Reader]] = {
    "python":   PythonReader,
    "python3":  PythonReader,
    "java":     JavaReader,
    "gdscript": GDScriptReader
}
