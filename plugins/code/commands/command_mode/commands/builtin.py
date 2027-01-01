# Python imports

# Lib imports

# Application imports
from ..dto import CommandEntry
from .buffers import Quit, SwitchFile
from .edit import Edit
from .file_commands import Write, WriteAll
from .file_type import FileType
from .global_lines import GlobalLines
from .help import Help
from .lines import Copy, Delete, Move
from .search import Search
from .sort import Sort
from .substitute import Substitute
from .transparency import Transparency



def get_builtin_commands(mode) -> list[CommandEntry]:
    """ The commands that 'CommandMode' has by itself. """
    opener     = mode.file_opener
    substitute = Substitute(mode.ask)
    # Note: Both ways repeat what either of them searched for.
    searched   = []

    commands   = [
        ("s",    "Replaces text: s/old/new/, with flags g, i, and c",     substitute),
        ("P",    "Replaces in the project: P s/old/new/g, or P *.py s/old/new/g. "
                 "P undo takes the last one back",                        mode.project),
        ("g",    "For lines that match: g/pattern/d deletes them, and "
                 "g/pattern/s/old/new/ replaces in them",                 GlobalLines(substitute)),
        ("v",    "Same as g, but for lines that don't match",             GlobalLines(substitute, True)),
        ("d",    "Deletes lines: 5,10d",                                  Delete()),
        ("m",    "Moves lines to after another: 5,10m 20",                Move()),
        ("t",    "Copies lines to after another: 5,10t 20",               Copy()),
        ("sort", "Sorts lines, with n by number, i to ignore case, and u to drop "
                 "duplicates. sort! reverses",                            Sort()),
        ("/",    "Goes to the next match: /pattern. / alone repeats",     Search("/", searched)),
        ("?",    "Same as /, but to the previous match",                  Search("?", searched)),
        ("!",    "Runs a shell command: !ls. With lines, such as %!sort, its output "
                 "replaces them",                                         mode.shell),
        ("e",    "Opens a file: e path. e! reloads the current one",      Edit(opener, mode.get_root)),
        ("w",    "Saves the file",                                        Write()),
        ("wa",   "Saves all files",                                       WriteAll(mode.get_files)),
        ("q",    "Closes the file. q! also does with unsaved changes",    Quit()),
        ("wq",   "Saves and closes the file",                             Quit(is_saving = True)),
        ("bn",   "Goes to the next open file",      SwitchFile(1, opener, mode.get_files)),
        ("bp",   "Goes to the previous open file",  SwitchFile(-1, opener, mode.get_files)),
        ("filetype", "Sets what the file is in: filetype sh. auto detects it, and without "
                 "a type it shows the current one",                       FileType()),
        ("transparency", "Sets the background from 0 for see-through to 100 for solid: "
                 "transparency 80. Without a number it shows the current one", Transparency()),
        ("help", "Lists the commands",                                    Help(mode.registry))
    ]

    return [ CommandEntry(*command) for command in commands ]
