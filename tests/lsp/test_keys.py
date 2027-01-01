# Python imports

# Lib imports

# Application imports
from ..harness.cases import KeysCase
from .messages import ERROR, WARNING, get_diagnostic
from .partagaz_case import SOURCE, PartagazCase



TOGGLE: str = "ctrl+m"



class PartagazKeys(PartagazCase, KeysCase):
    capabilities = { "codeActionProvider": True }

    def setUp(self):
        super(PartagazKeys, self).setUp()

        self.server.answers["textDocument/codeAction"] = [ { "title": "fix", "edit": {
            "changes": {}
        } } ]
        self.report(
            get_diagnostic(ERROR, 1, 0, "one"), get_diagnostic(WARNING, 0, 0, "two")
        )
        self.app.view.grab_focus()
        self.app.wait(100)

    def assert_focus(self, name: str):
        """ One of editor, findings, fixes, and log. """
        fix     = self.panel.fixes_list.list_box.get_row_at_index(0)
        widgets = {
            self.app.view:                 "editor",
            self.panel.tree_view:          "findings",
            self.panel.log_list.tree_view: "log",
            fix:                           "fixes"
        }
        self.assertEqual( widgets.get( self.app.window.get_focus() ), name )
        self.assertEqual( self.panel.is_visible(), not name == "editor" )


    def test_opening_and_closing(self):
        for keys in [ [TOGGLE, TOGGLE], [TOGGLE, "Escape"] ]:
            self.press(keys[0])
            self.app.wait(300)
            self.assert_focus("findings")
            self.press(keys[1])
            self.assert_focus("editor")

        self.assert_text(SOURCE)

    def test_moving_around(self):
        self.press(TOGGLE)
        self.app.wait(400)

        for key, place in [
            ( "Tab",        "fixes" ),
            ( "Right",      "fixes" ),
            ( "Left",       "findings" ),
            ( "Left",       "findings" ),
            ( "ctrl+Tab",   "findings" ),
            ( "ctrl+Left",  "log" ),
            ( "Tab",        "log" ),
            ( "Left",       "log" ),
            ( "ctrl+Left",  "findings" ),
            ( "Right",      "fixes" ),
            ( "ctrl+Right", "log" )
        ]:
            self.press(key)
            # Note: Coming back to the findings asks for their fixes again.
            self.app.wait(400)
            with self.subTest(key = key): self.assert_focus(place)

        self.press(TOGGLE)
        self.assert_focus("editor")
        self.press(TOGGLE)
        self.assert_focus("log")

    def test_selecting(self):
        self.press(TOGGLE)
        self.app.wait(300)
        self.press("Down")
        self.assertEqual(self.panel._get_selected().message, "two")
        self.press("Return")
        self.assertEqual( self.app.cursor, (0, 0) )

    def test_logging_does_not_get_in_the_way(self):
        self.type("abc")
        logger.error("while typing")
        self.type("def")
        self.expect_error("while typing")
        self.assertIn("abcdef", self.app.text)
        self.assert_focus("editor")
