# Python imports
from pathlib import Path

# Lib imports

# Application imports
from ..dto import Breakpoint
from .buffer_marks import BufferMarks



class Breakpoints:
    """ All breakpoints, by the path of their file. """

    def __init__(self):
        super(Breakpoints, self).__init__()

        self._files: dict[str, list[Breakpoint]] = {}
        self._types: dict[str, str]              = {}
        self._marks: dict[str, BufferMarks]      = {}
        self._on_changed: callable               = None


    def set_callback(self, on_changed: callable):
        """ Gets the path of the file whose breakpoints changed. """
        self._on_changed = on_changed

    def load(self, data: dict):
        for path, entry in data.items():
            self._types[path] = entry.get("type", "")
            self._files[path] = [ Breakpoint(line = item["line"]) for item in entry["breakpoints"] ]

    def to_dict(self) -> dict:
        return {
            path: {
                "type":        self._types[path],
                "breakpoints": [ { "line": item.line } for item in breakpoints ]
            }
            for path, breakpoints in self._files.items() if breakpoints
        }

    def attach(self, file):
        """ Follows the edits of a loaded file. """
        path = self._to_path(file)
        self.detach(file)
        if not path: return

        self._types[path] = file.ftype
        marks             = BufferMarks( file.buffer, self._files.setdefault(path, []) )
        marks.set_callback(self._on_marks_changed)

        self._marks[path] = marks

    def copy_to(self, file):
        """ A file that's saved under another name starts with the same ones. """
        path = self._to_path(file)
        old  = self.get_path(file.buffer)
        if not old or old == path or self._files.get(path): return

        self._types[path] = file.ftype
        self._files[path] = [ Breakpoint(line = item.line) for item in self._files[old] ]

    def detach(self, file):
        for path, marks in list( self._marks.items() ):
            if not marks.buffer is file.buffer: continue

            marks.tear_down()
            del self._marks[path]

    def tear_down(self):
        for marks in self._marks.values():
            marks.tear_down()

        self._marks.clear()

    def toggle(self, buffer, line: int) -> bool:
        """ Returns False if the buffer isn't one of a saved file. """
        path = self.get_path(buffer)
        if not path: return False

        marks      = self._marks[path]
        breakpoint = self.get_at(buffer, line)

        marks.remove(breakpoint) if breakpoint else marks.add( Breakpoint(line = line) )
        self._on_changed(path)

        return True

    def get_at(self, buffer, line: int) -> Breakpoint:
        path = self.get_path(buffer)
        if not path: return

        return next( (item for item in self._files[path] if item.line == line), None )

    def get_path(self, buffer) -> str:
        for path, marks in self._marks.items():
            if marks.buffer is buffer: return path

        return ""

    def get_for(self, file_types: list[str]) -> dict[str, list[Breakpoint]]:
        """ Those in files that still exist, and are of these types. """
        return {
            path: breakpoints for path, breakpoints in self._files.items()
            if breakpoints and self._types[path] in file_types and Path(path).is_file()
        }

    def get_type(self, path: str) -> str:
        return self._types[path]

    def update_type(self, file):
        path = self.get_path(file.buffer)
        if path: self._types[path] = file.ftype

    def get_all_in(self, path: str) -> list[Breakpoint]:
        return self._files[path]

    def reset(self):
        """ What a server told about them only counts for its session. """
        for breakpoints in self._files.values():
            for breakpoint in breakpoints:
                breakpoint.reset()

    def _on_marks_changed(self, marks: BufferMarks):
        self._on_changed( self.get_path(marks.buffer) )

    def _to_path(self, file) -> str:
        if file.fpath == "buffer": return ""
        return str( Path(file.fpath).resolve() )
