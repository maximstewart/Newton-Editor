# Python imports
from unittest import mock

# Lib imports
from gi.repository import Gio
from gi.repository import Gtk

# Application imports
from .case import CommandModeCase



class FileType(CommandModeCase):
    def setUp(self):
        super(FileType, self).setUp()
        self.leave()
        self.path = self.write("tool.conf", "echo hi\n")
        self.app.open(self.path)
        self.detected = self.app.file.ftype
        self.toggle()

    def get_language(self) -> str:
        language = self.app.buffer.get_language()
        return language.get_id() if language else ""

    def assert_type(self, language: str, ftype: str):
        self.assertEqual( (self.get_language(), self.app.file.ftype), (language, ftype) )

    def get_rows(self, text: str) -> list[str]:
        """ What the popup lists after typing it. """
        self.panel.entry.set_text(text)
        popup = self.panel.popup
        return [ row[0] for row in popup.store ] if popup.is_open() else []

    def open_menu(self, view) -> Gtk.Menu:
        menu = Gtk.Menu()
        view.emit("populate-popup", menu)
        return menu

    def find_item(self, menu: Gtk.Menu):
        return next( (
            item for item in menu.get_children() if item.get_label() == "File Type..."
        ), None )


    def test_setting(self):
        for text, language, ftype in [
            ("sh", "sh", "shellscript"), ("cpp", "cpp", "c++src"), ("JavaScript", "js", "javascript"),
            ("bash", "sh", "shellscript"), ("C#", "c-sharp", "csharp"), ("python", "python", "python")
        ]:
            self.run_command(f"filetype {text}")
            self.assert_type(language, ftype)
            self.assert_says(f"It's now {language} (")

        self.assertEqual(self.state, "COMMAND")
        self.assertEqual( self.path.read_text(), "echo hi\n" )

    def test_showing_and_detecting(self):
        language = self.get_language()
        self.run_command("filetype")
        self.assert_says("detected")
        self.run_command("filetype sh")
        self.run_command("filetype")
        self.assert_says("It's sh (sh), set by hand")
        self.run_command("filetype auto")
        self.assert_says("detected")
        self.assert_type(language, self.detected)

    def test_unknown(self):
        self.assert_error("filetype nope", "Unknown type: nope")
        self.assertEqual(self.app.file.ftype, self.detected)

    def test_it_is_kept(self):
        self.run_command("filetype sh")
        for command in ["w", "e!"]:
            self.app.set_text("x\n")
            self.run_command(command)
            self.assert_type("sh", "shellscript")

        self.leave()
        self.app.close_files()
        self.app.open(self.path)
        self.assertEqual(self.app.file.ftype, self.detected)

    def test_before_the_first_save(self):
        self.leave()
        self.app.view.command.exec("new_file")
        self.toggle()
        self.run_command("filetype sh")
        self.assert_type("sh", "buffer")

        target = Gio.File.new_for_path( str(self.folder / "fresh") )
        dialog = mock.Mock(return_value = target)
        with mock.patch.dict( event_system.subscribers, { "save-file-dialog": [dialog] } ):
            self.app.view.command.exec("save_file")

        self.assertEqual(dialog.call_count, 1)
        self.assert_type("sh", "shellscript")

    def test_not_on_the_disk_yet(self):
        self.run_command(f"e {self.folder}/new")
        for text, ftype in [ ("sh", "shellscript"), ("auto", "octet-stream") ]:
            self.run_command(f"filetype {text}")
            self.assertEqual(self.app.file.ftype, ftype)

    def test_popup(self):
        self.assertEqual( self.get_rows("filetype ")[0], "auto" )
        self.assertGreater( len( self.get_rows("filetype ") ), 100 )
        self.assertEqual( self.get_rows("filetype sh"), ["sh"] )
        self.assertEqual( self.get_rows("filetype javas")[0], "js" )
        self.assertEqual( self.get_rows("filetype nope"), [] )
        self.assertEqual( self.get_rows("sort x"), [] )
        # Note: These are only parts of other languages.
        self.assertNotIn( "js-val", self.get_rows("filetype js") )

        self.get_rows("filetype gds")
        self.press("Tab")
        self.assertEqual(self.line, "filetype gdscript")

    def test_menu(self):
        self.leave()
        for _ in range(2):
            menu = self.open_menu(self.app.view)
            self.find_item(menu).activate()
            self.app.wait(100)
            self.assertEqual( (self.state, self.line), ("COMMAND", "filetype ") )
            self.assertTrue( self.panel.popup.is_open() )

        self.leave()
        self.app.unload_plugin("command_mode")
        self.assertIsNone( self.find_item( self.open_menu(self.app.view) ) )
        self.app.load_plugin("command_mode")
