# Python imports
from types import SimpleNamespace

# Lib imports
from gi.repository import Gdk

# Application imports
from .case import CommandModeCase



class EnteringAndLeaving(CommandModeCase):
    plugins = ["command_mode", "split_pane"]

    def _control_click(self):
        states = self.app.ask("get_source_views", "source_views").state_manager
        event  = SimpleNamespace(get_state = lambda: Gdk.ModifierType.CONTROL_MASK)
        states.handle_button_press_event(self.app.view, event)

    def assert_left(self):
        self.assertEqual(self.state, "INSERT")
        self.assertFalse( self.panel.get_visible() )


    def test_entering(self):
        self.assertEqual(self.state, "COMMAND")
        self.assertTrue( self.panel.get_visible() )
        self.assertTrue( self.panel.entry.is_focus() )
        self.assertFalse( self.panel.output.get_visible() )

    def test_escape_leaves(self):
        self.press("Escape")
        self.assert_left()
        self.assertTrue( self.app.view.is_focus() )

    def test_its_key_leaves(self):
        event = SimpleNamespace( keyval = ord("i"), state = Gdk.ModifierType.CONTROL_MASK )
        self.panel._on_key_release(self.panel.entry, event)
        self.assert_left()

    def test_control_click_stays(self):
        self._control_click()
        self.assertEqual(self.state, "COMMAND")

    def test_focus_goes_to_the_line(self):
        self.app.focus(self.app.view)
        self.app.wait_for(self.panel.entry.is_focus, "the line to get the focus")
        self.assertEqual(self.state, "COMMAND")

    def test_from_several_cursors(self):
        self.toggle()
        self._control_click()
        self.assertEqual(self.state, "MULTIINSERT")

        self.toggle()
        self.assertEqual(self.state, "COMMAND")
        self.assertFalse(self.app.buffer.is_multi_insert)

        self.toggle()
        self.assertEqual(self.state, "INSERT")

    def test_independent_views_are_left_alone(self):
        self.leave()
        view       = self.app.view
        state      = view.state
        view.state = type(state).INDEPENDENT

        self.toggle()
        self.assertEqual(self.state, "INDEPENDENT")
        self.assertIsNone(self.mode.view)
        view.state = state

    def test_another_pane(self):
        first  = self.app.view
        self.leave()
        second = self.app.split_view()
        self.addCleanup( lambda: second in self.app.get_views() and self.app.close_split(second) )

        self.app.focus(first)
        self.toggle()
        self.assertEqual([first.state.name, second.state.name], ["COMMAND", "INSERT"])

        self.app.focus(second)
        self.assert_left()
        self.assertEqual(first.state.name, "INSERT")
        self.assertIs(self.app.view, second)

        self.toggle()
        self.assertEqual(second.state.name, "COMMAND")
        self.app.close_split(second)
        self.assertIsNone(self.mode.view, "Closing the pane should leave")

    def test_unloading(self):
        import core.widgets.code.command_system.commands as commands

        view = self.app.view
        self.app.unload_plugin("command_mode")
        self.assertEqual(self.state, "INSERT")
        self.assertTrue( view.is_focus() )
        self.assertFalse( hasattr(commands, "toggle_command_mode") )
        self.assertFalse( hasattr(commands, "focus_command_line") )

        self.app.load_plugin("command_mode")
        self.toggle()
        self.assertEqual(self.state, "COMMAND")
        self.assertTrue( self.panel.get_visible() )



class Line(CommandModeCase):
    def test_empty_line_does_nothing(self):
        self.run_command("  ")
        self.assertEqual(self.messages, [])

    def test_unknown_commands(self):
        for command in ["nope", "foo bar"]: self.assert_error(command, "Unknown command")

    def test_help(self):
        self.run_command("help")
        self.assertTrue( any(text.startswith(":P ") for text in self.messages) )
        self.assertTrue( any("Goes to a line" in text for text in self.messages) )

    def test_earlier_commands(self):
        for command in ["1", "$", "help"]: self.run_command(command)
        self.panel.set_text("draft")

        seen = []
        for _ in range(5):
            self.press("Up")
            seen.append(self.line)

        self.assertEqual(seen, ["help", "$", "1", "1", "1"])

        self.press("Down", "Down", "Down", "Down")
        self.assertEqual(self.line, "draft")

    def test_tab_switches_to_the_output(self):
        self.run_command("help")
        output = self.panel.output.tree_view

        self.press("Tab")
        self.assertTrue( output.is_focus() )
        self.press("Tab", widget = output)
        self.assertTrue( self.panel.entry.is_focus() )
        self.assertEqual(self.state, "COMMAND")

    def test_going_to_lines(self):
        self.app.set_text("a\nb\nc\nd")

        for command, line in [("2", 1), ("$", 3), ("0", 0), (".+2", 2), ("$-1", 2)]:
            with self.subTest(command = command):
                self.run_command(command)
                self.assertEqual(self.app.cursor[0], line)

        self.assert_error("99", "aren't that many")
