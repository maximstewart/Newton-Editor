# Python imports
from dataclasses import asdict
from pathlib import Path

# Lib imports

# Application imports
from ..dto import Breakpoint
from ..utils.addresses import get_identity, is_address
from .buffer_marks import BufferMarks



# Note: The rest only counts for a session.
SAVED: list[str] = ["line", "is_enabled", "condition", "hit_condition", "log_message"]



class Breakpoints:
    """ All breakpoints, by the path of their file, or the address of library code. """

    def __init__(self):
        super(Breakpoints, self).__init__()

        self._files: dict[str, list[Breakpoint]] = {}
        self._types: dict[str, str]              = {}
        # Note: Only of library code, as paths tell it.
        self._names: dict[str, str]              = {}
        self._marks: dict[str, BufferMarks]      = {}
        self._on_changed: callable               = None


    def set_callback(self, on_changed: callable):
        """ Gets the path of the file whose breakpoints changed. """
        self._on_changed = on_changed

    def load(self, data: dict):
        for path, entry in data.items():
            self._types[path] = entry.get("type", "")
            if entry.get("name"): self._names[path] = entry["name"]
            self._files[path] = [ self._from_dict(item) for item in entry["breakpoints"] ]

    def to_dict(self) -> dict:
        return {
            path: {
                "type":        self._types[path],
                **( { "name": self._names[path] } if path in self._names else {} ),
                "breakpoints": [ self._to_dict(item) for item in breakpoints ]
            }
            for path, breakpoints in self._files.items() if breakpoints
        }

    def attach(self, file):
        """ Follows the edits of a loaded file. """
        path = self._to_path(file)
        self.detach(file)
        if not path: return

        self._types[path] = getattr(file, "library_type", file.ftype)
        if is_address(path): self._names[path] = file.fname

        marks             = BufferMarks( file.buffer, self._files.setdefault(path, []) )
        marks.set_callback(self._on_marks_changed)

        self._marks[path] = marks

    def copy_to(self, file):
        """ A file that's saved under another name starts with the same ones. """
        path = self._to_path(file)
        old  = self.get_path(file.buffer)
        if not old or old == path or is_address(old) or self._files.get(path): return

        self._types[path] = file.ftype
        self._files[path] = [ self._from_dict( self._to_dict(item) ) for item in self._files[old] ]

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

    def remove(self, path: str, breakpoint: Breakpoint):
        if not breakpoint in self._files.get(path, []): return

        # Note: There are no marks if the file isn't loaded.
        marks = self._marks.get(path)
        marks.remove(breakpoint) if marks else self._files[path].remove(breakpoint)
        self._on_changed(path)

    def note_change(self, breakpoint: Breakpoint):
        """ To be called after changing anything but its line. """
        path = self.get_path_of(breakpoint)
        if path: self._on_changed(path)

    def get_path_of(self, breakpoint: Breakpoint) -> str:
        return next(
            (path for path, breakpoints in self._files.items() if breakpoint in breakpoints), ""
        )

    def get_all(self) -> list[tuple[str, Breakpoint]]:
        """ Those in code that still exists, with the path of their file. """
        return [
            (path, breakpoint)
            for path, breakpoints in sorted( self._files.items() )
            if breakpoints and self._exists(path)
            for breakpoint in sorted(breakpoints, key = lambda item: item.line)
        ]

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
            if breakpoints and self._types[path] in file_types and self._exists(path)
        }

    def get_type(self, path: str) -> str:
        return self._types[path]

    def get_names(self) -> dict[str, str]:
        """ Of the files that don't have theirs in the path. """
        return self._names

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

    def _to_dict(self, breakpoint: Breakpoint) -> dict:
        defaults = asdict( Breakpoint() )

        return {
            name: value for name, value in asdict(breakpoint).items()
            if name == "line" or name in SAVED and not value == defaults[name]
        }

    def _from_dict(self, data: dict) -> Breakpoint:
        return Breakpoint(
            line = data["line"], **{ name: data[name] for name in SAVED[1:] if name in data }
        )

    def _exists(self, path: str) -> bool:
        return is_address(path) or Path(path).is_file()

    def _to_path(self, file) -> str:
        if not file.fpath == "buffer": return str( Path(file.fpath).resolve() )

        address = getattr(file, "library_uri", "")
        # Note: It could have been found in another way when they were set.
        return next(
            ( path for path in self._files if get_identity(path) == get_identity(address) ),
            address
        )
