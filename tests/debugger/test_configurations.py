# Python imports
from unittest import mock

# Lib imports

# Application imports
from ..harness.requirements import DEBUGPY
from .case import DebuggerCase



SOURCE: str = """
import os, sys
print("env", os.environ.get("FOO"), sys.argv[1:], os.getcwd())
"""



class Configurations(DebuggerCase):
    requires = [DEBUGPY]

    def setUp(self):
        super(Configurations, self).setUp()
        self.path = self.open("main.py", SOURCE)

    @property
    def dialog(self):
        return self.debugger.launcher.dialog

    def get_choices(self) -> list[str]:
        return [ row[0] for row in self.panel.toolbar.configurations.get_model() ]

    def assert_refused(self, reason: str):
        session = self.session
        self.act("start")
        self.app.wait(50)
        self.assertIn(reason, self.status)
        self.assertIs(self.session, session, "Nothing should be started")


    def test_dialog(self):
        self.assertEqual( self.get_choices(), ["Current file"] )

        # Note: A hidden display has no focus, so it'd close right away.
        with mock.patch.object(self.dialog, "_on_focus_out_event"):
            self.act("edit")
            self.app.wait(200)

            form = self.dialog.form
            self.assertEqual( form._entries["program"].get_text(), "main.py" )
            form._entries["name"].set_text("Main <b>")
            form._entries["arguments"].set_text('--x "a b"')
            form.environment.get_buffer().set_text("FOO=bar=1\n\n B = 2 ")
            # Note: Two with the same name couldn't be told apart.
            for _ in range(2): self.dialog.copy_bttn.clicked()
            form._entries["name"].set_text("Main <b> (copy)")
            self.dialog.hide()

        self.app.wait(100)
        self.assertEqual( self.get_choices(), [
            "Current file", "Main <b>", "Main <b> (copy)", "Main <b> (copy) 2"
        ] )

        self.panel.toolbar.configurations.set_active(1)
        saved = self.saved["projects"][ str(self.folder) ]
        self.assertEqual(saved["selected"], "Main <b>")
        self.act("start")
        self.wait_until_ended()
        self.assertIn(
            f"env bar=1 ['--x', 'a b'] {self.folder}", self.get_console().replace("\n", "")
        )

    def test_build_command(self):
        configuration = self.add_configuration(
            adapter = "python", program = "main.py", environment = "FOO=1",
            build   = "echo building $FOO; sleep 0.5; touch built"
        )
        self.act("start")
        self.assertEqual(self.status, "Building...")
        self.assertTrue( self.panel.toolbar.stop_bttn.get_sensitive() )
        self.app.wait_for(lambda: self.session and self.is_ended(), "it to end", 20)
        self.app.wait(200)
        self.assertIn( "building 1", self.get_console() )
        self.assertTrue( (self.folder / "built").exists() )

        configuration.build = "exit 3"
        self.act("start")
        self.assert_soon(
            lambda: self.status, "The build command failed with exit code 3"
        )

        configuration.build = "sleep 77 & sleep 78"
        self.act("start")
        self.app.wait_for(lambda: len( self.find_processes("sleep 7") ) >= 2, "the command")
        self.act("stop")
        self.assertEqual(self.status, "Stopped")
        self.assert_no_processes("sleep 7")

    def test_what_can_not_be_started(self):
        for fields, reason in [
            ( { "arguments": '"a' },        "The arguments" ),
            ( { "environment": "zz" },      "NAME=value" ),
            ( { "folder": "/nope" },        "no folder" ),
            ( { "program": "nope.py" },     "no '" ),
            ( { "program": "" },            "no program" ),
            ( { "adapter": "cpp" },         "No debugger" ),
            ( { "address": "abc" },         "needs a port" ),
            ( { "address": "localhost:" },  "needs a port" ),
            ( { "address": "host:99999" },  "needs a port" )
        ]:
            with self.subTest(**fields):
                self.add_configuration(
                    **{ "adapter": "python", "program": "main.py", **fields }
                )
                self.assert_refused(reason)

    def test_other_project(self):
        self.add_configuration(adapter = "python", program = "main.py")
        self.assertEqual( len( self.get_choices() ), 2 )

        (self.folder / "other" / ".git").mkdir(parents = True)
        self.open("other/file.py", "z = 1\nprint(z)\n")
        self.assertEqual( self.debugger.projects.root, str(self.folder / "other") )
        self.assertEqual( self.get_choices(), ["Current file"] )

        # Note: What's running stays shown, even if it's about another project.
        self.toggle(1)
        self.start(1)
        self.app.open(self.path)
        self.app.wait(100)
        self.assertEqual( self.debugger.projects.root, str(self.folder / "other") )
        self.finish()
        self.assert_soon( lambda: self.debugger.projects.root, str(self.folder) )
        self.assertEqual( len( self.get_choices() ), 2 )
