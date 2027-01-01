# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class Theme:
    """
        theme_id: What it's called in commands and in the settings.
        editor:   Colors of the editor itself, such as of the current line.
        styles:   How code looks, by the names that the queries use. Each can have a
                  'color', 'bold', and 'italic'.
    """
    theme_id: str           = ""
    name: str               = ""
    editor: dict[str, str]  = field(default_factory = dict)
    styles: dict[str, dict] = field(default_factory = dict)
