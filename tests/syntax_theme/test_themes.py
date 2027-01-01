# Python imports
from unittest import mock

# Lib imports
from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from ..command_mode.case import CommandModeCase
from .case import PREFIX, SyntaxCase



THEMES: set[str] = {
    "one-dark", "dracula", "solarized-dark", "solarized-light", "monokai", "nord", "gruvbox",
    "tomorrow-night", "github-dark", "github-light", "twilight", "cobalt"
}
CODE: str        = "def f(): ... # a\n"



class Themes(SyntaxCase):
    plugins = [*SyntaxCase.plugins, "split_pane"]

    def get_color(self, offset: int) -> str:
        """ What's drawn there for the code. """
        itr = self.app.buffer.get_iter_at_offset(offset)
        tag = next( tag for tag in itr.get_tags() if (tag.props.name or "").startswith(PREFIX) )
        red, green, blue = [
            round(part * 255) for part in list( tag.props.foreground_rgba.copy() )[:3]
        ]
        return f"#{red:02x}{green:02x}{blue:02x}"

    def find_menu(self) -> Gtk.Menu:
        menu = Gtk.Menu()
        self.app.view.emit("populate-popup", menu)
        item = next( (
            item for item in menu.get_children() if item.get_label() == "Syntax Theme"
        ), None )
        # Note: Kept, as it'd be gone with the menu otherwise.
        self._menu = menu
        return item.get_submenu() if item else None


    def test_all_themes(self):
        themes = self.plugin.themes.get_all()
        self.assertEqual( { theme.theme_id for theme in themes }, THEMES )
        for theme in themes:
            self.assertEqual( set(theme.styles), set(themes[0].styles), theme.theme_id )
            self.assertEqual( set(theme.editor), set(themes[0].editor), theme.theme_id )
            colors = [ style["color"] for style in theme.styles.values() if "color" in style ]
            for color in [ *colors, *theme.editor.values() ]:
                self.assertTrue( Gdk.RGBA().parse(color), (theme.theme_id, color) )

            look = self.plugin.style_schemes.get_look(theme)
            self.assertIsNotNone( look.scheme.get_style("def:comment") )
            self.assertIsNone( look.plain_scheme.get_style("def:comment") )
            self.assertIsNotNone( look.plain_scheme.get_style("current-line") )

    def test_switching(self):
        self.open_code("a.py", CODE)
        self.assertEqual( self.get_color(0), "#c678dd" )
        self.set_theme("dracula")
        self.assertEqual( self.get_color(0), "#ff79c6" )
        self.assertEqual(self.scheme_id, "syntax-theme-dracula-plain")
        self.assertEqual(self.app.view.syntax_theme.get_id(), "syntax-theme-dracula")
        self.assertEqual(self.read_saved(), "dracula")

        # Note: The core does this when saving under another name.
        self.app.buffer.set_style_scheme(self.app.view.syntax_theme)
        self.assertEqual(self.scheme_id, "syntax-theme-dracula-plain")

        # Note: One that's opened later, and one that GtkSource highlights.
        self.open_code("b.py", CODE)
        self.assertEqual( self.get_color(0), "#ff79c6" )
        self.app.open( self.write("a.gd", CODE) )
        self.assertEqual(self.scheme_id, "syntax-theme-dracula")

    def test_remembering(self):
        self.set_theme("nord")
        self.app.unload_plugin("syntax_theme")
        self.app.load_plugin("syntax_theme")
        self.assertEqual(self.plugin.themes.picked.theme_id, "nord")

        for content in ["{", "[]", "{}", "{\"theme\": 5}", "{\"theme\": \"nope\"}"]:
            self.app.unload_plugin("syntax_theme")
            self.save_path.write_text(content)
            self.app.load_plugin("syntax_theme")
            self.assertEqual(self.plugin.themes.picked.theme_id, "one-dark", content)

    def test_unloading(self):
        """ All get the style from the settings back, also files that aren't shown. """
        own    = settings_manager.settings.theming.syntax_theme
        second = self.app.split_view()
        self.addCleanup(self.app.close_split, second)
        self.open_code("a.py", CODE)
        buffers = [self.app.buffer]
        self.open_code("b.js", "let a;\n")
        buffers.append(self.app.buffer)
        # Note: One that hasn't been shown yet, which gets its style from the view.
        buffers.append( self.app.ask("add_new_file", "files", view = self.app.view).buffer )
        buffers[-1].set_style_scheme(self.app.view.syntax_theme)
        sizes   = [ buffer.get_tag_table().get_size() for buffer in buffers ]

        self.app.unload_plugin("syntax_theme")
        for buffer, size in zip(buffers, sizes):
            self.assertEqual(buffer.get_style_scheme().get_id(), own)
            self.assertEqual( self.get_parts(buffer), [] )
            if not buffer is buffers[-1]: self.assertLess( buffer.get_tag_table().get_size(), size )

        for view in self.app.get_views(): self.assertEqual(view.syntax_theme.get_id(), own)
        self.app.set_text("let b;\n")
        self.app.open( self.write("c.py", CODE) )
        self.assertEqual(self.scheme_id, own)

        self.app.load_plugin("syntax_theme")
        self.wait_until_colored()
        self.assertEqual( self.get_parts(), [
            ("def", "keyword"), ("f", "function"), ("# a", "comment")
        ] )

    def test_off_and_on(self):
        own = settings_manager.settings.theming.syntax_theme
        self.set_theme("nord")
        self.open_code("a.py", CODE)
        first = self.app.buffer

        self.plugin.set_on(False)
        self.assertEqual( (self.scheme_id, self.get_parts()), (own, []) )
        # Note: Nothing of this may turn it on again.
        second = self.app.split_view()
        self.addCleanup(self.app.close_split, second)
        self.app.focus(second)
        self.app.open( self.write("b.py", CODE) )
        self.assertEqual( (self.scheme_id, second.syntax_theme.get_id()), (own, own) )
        self.plugin.set_on(False)
        self.assertEqual(self.scheme_id, own)

        self.app.unload_plugin("syntax_theme")
        self.assertEqual(self.scheme_id, own)
        self.app.load_plugin("syntax_theme")
        self.assertFalse(self.plugin.themes.is_on)
        self.assertEqual(self.scheme_id, own)

        self.plugin.set_on(True)
        self.wait_until_colored()
        self.assertEqual(self.scheme_id, "syntax-theme-nord-plain")
        self.assertIn( ("def", "keyword"), self.get_parts() )
        self.app.open( self.folder / "a.py" )
        self.assertEqual(first.get_style_scheme().get_id(), "syntax-theme-nord-plain")

        # Note: Picking one turns it on too.
        self.plugin.set_on(False)
        self.set_theme("dracula")
        self.assertEqual(self.scheme_id, "syntax-theme-dracula-plain")

    def test_two_panes(self):
        self.open_code("a.py", CODE)
        buffer = self.app.buffer
        second = self.app.split_view()
        self.assertEqual(second.syntax_theme.get_id(), "syntax-theme-one-dark")
        self.app.focus(second)
        self.open_code("b.py", CODE)
        self.set_theme("monokai")
        for view in self.app.get_views():
            self.assertEqual(view.syntax_theme.get_id(), "syntax-theme-monokai")

        self.app.close_split(second)
        self.assertEqual( len(self.plugin.painter._views), len( self.app.get_views() ) )
        self.assertEqual(buffer.get_style_scheme().get_id(), "syntax-theme-monokai-plain")

    def test_closing_files(self):
        self.open_code("a.py", CODE)
        buffer = self.app.buffer
        self.app.view.command.exec("close_file")
        self.assertNotIn(buffer, self.plugin.painter._highlighters)

    def test_others_stay_on_top(self):
        self.open_code("a.py", CODE)
        buffer = self.app.buffer
        buffer.apply_tag_by_name(buffer.search_highlight_key, *buffer.get_bounds())
        names  = [ tag.props.name for tag in buffer.get_start_iter().get_tags() ]
        # Note: The last one is on top.
        self.assertLess(
            names.index(f"{PREFIX}keyword"), names.index(buffer.search_highlight_key)
        )

    def test_menu(self):
        items = self.find_menu().get_children()
        self.assertEqual( len(items), len(THEMES) + 1 )
        self.assertEqual( [ item.get_label() for item in items if item.get_active() ], ["One Dark"] )

        next( item for item in items if item.get_label() == "Cobalt" ).activate()
        self.assertEqual(self.plugin.themes.picked.theme_id, "cobalt")
        items = self.find_menu().get_children()
        self.assertEqual( [ item.get_label() for item in items if item.get_active() ], ["Cobalt"] )

        items[0].activate()
        self.assertFalse(self.plugin.themes.is_on)
        items = self.find_menu().get_children()
        self.assertEqual( [ item.get_label() for item in items if item.get_active() ], ["Off"] )
        items[1].activate()
        self.assertTrue(self.plugin.themes.is_on)

        self.app.unload_plugin("syntax_theme")
        self.assertIsNone( self.find_menu() )

    def test_without_tree_sitter(self):
        """ GtkSource does it then, until it's there. """
        self.app.unload_plugin("syntax_theme")
        with mock.patch.dict( "sys.modules", { "tree_sitter.tree_sitter": None } ):
            self.app.load_plugin("syntax_theme")
            self.app.open( self.write("a.py", CODE) )
            self.assertEqual(self.scheme_id, "syntax-theme-one-dark")

        self.app.emit("focused_view", view = self.app.view)
        self.wait_until_colored()
        self.assertIn( ("def", "keyword"), self.get_parts() )



class ThemeCommand(CommandModeCase):
    plugins = [ *CommandModeCase.plugins, "tree_sitter", "syntax_theme" ]

    def test_command(self):
        plugin = self.app.get_plugin("syntax_theme")
        self.addCleanup( lambda: plugin.set_theme( plugin.themes.find("one-dark") ) )

        self.run_command("theme")
        self.assert_says("It's one-dark")
        for text, theme_id in [ ("dracula", "dracula"), ("Solarized Light", "solarized-light") ]:
            self.run_command(f"theme {text}")
            self.assert_says(f"It's now {theme_id}")
            self.assertEqual(plugin.themes.picked.theme_id, theme_id)

        self.assert_error("theme nope", "Unknown theme: nope")
        self.run_command("theme off")
        self.assert_says("It's now off")
        self.run_command("theme")
        self.assert_says("It's off. 'theme on' goes back to solarized-light")
        self.panel.entry.set_text("theme o")
        self.assertEqual( [ row[0] for row in self.panel.popup.store ], ["one-dark", "on"] )
        self.run_command("theme on")
        self.assert_says("It's now solarized-light")
        self.panel.entry.set_text("theme o")
        self.assertEqual( [ row[0] for row in self.panel.popup.store ], ["one-dark", "off"] )

        self.panel.entry.set_text("theme sol")
        rows = [ row[0] for row in self.panel.popup.store ]
        self.assertEqual( rows, ["solarized-dark", "solarized-light"] )

    def test_loading_order(self):
        self.leave()
        self.app.unload_plugin("command_mode")
        self.app.load_plugin("command_mode")
        self.toggle()
        self.run_command("theme")
        self.assert_says("It's one-dark")
        self.app.unload_plugin("syntax_theme")
        self.assert_error("theme", "theme")
