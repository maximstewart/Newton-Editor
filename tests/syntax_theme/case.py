# Python imports
import json

from pathlib import Path

# Lib imports
from gi.repository import GtkSource

# Application imports
from ..harness.cases import NewtonCase
from ..harness.requirements import TREE_SITTER



PREFIX: str = "syntax-theme:"



class SyntaxCase(NewtonCase):
    """ Reads how code is styled, as names that the themes use, such as 'keyword'. """

    plugins  = ["tree_sitter", "syntax_theme"]
    requires = [TREE_SITTER]

    def setUp(self):
        super(SyntaxCase, self).setUp()
        self.addCleanup(self._reset_theme)

    @property
    def plugin(self):
        return self.app.get_plugin("syntax_theme")

    @property
    def save_path(self) -> Path:
        return Path( settings_manager.path_manager.get_home_config_path() ) / "syntax_theme.json"

    @property
    def scheme_id(self) -> str:
        return self.app.buffer.get_style_scheme().get_id()

    def _reset_theme(self):
        self.app.load_plugin("syntax_theme")
        self.set_theme("one-dark")

    def set_theme(self, name: str):
        self.plugin.set_theme( self.plugin.themes.find(name) )

    def read_saved(self) -> str:
        return json.loads( self.save_path.read_text() )["theme"]

    def open_code(self, name: str, text: str):
        self.app.open( self.write(name, text) )
        self.wait_until_colored()

    def wait_until_colored(self, buffer: GtkSource.Buffer = None):
        highlighter = self.get_highlighter(buffer or self.app.buffer)
        self.app.wait_for(
            lambda: not highlighter._has_changed and not highlighter._pending, "the colors", 20
        )

    def get_highlighter(self, buffer: GtkSource.Buffer):
        return self.plugin.painter._highlighters[buffer]

    def get_parts(self, buffer: GtkSource.Buffer = None) -> list[tuple[str, str]]:
        """ All code that isn't normal text, with the style it got. """
        buffer = buffer or self.app.buffer
        itr    = buffer.get_start_iter()
        parts  = []
        while not itr.is_end():
            start = itr.copy()
            itr.forward_to_tag_toggle(None)
            names = self.get_names(start)
            if not names: continue

            text  = buffer.get_text(start, itr, True)
            # Note: Other tags can split them.
            if parts and parts[-1][2] == start.get_offset() and parts[-1][1] == names[0]:
                text = parts.pop()[0] + text

            self.assertEqual(len(names), 1, f"{text!r} has several styles: {names}")
            parts.append( (text, names[0], itr.get_offset()) )

        return [ (text, name) for text, name, _ in parts ]

    def get_names(self, itr) -> list[str]:
        names = [ tag.get_property("name") or "" for tag in itr.get_tags() ]
        return [ name.removeprefix(PREFIX) for name in names if name.startswith(PREFIX) ]
