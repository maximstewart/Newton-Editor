# Python imports
from pathlib import Path
from unittest import mock

# Lib imports
from gi.repository import Gio

# Application imports
from ..harness.requirements import TREE_SITTER
from ..lsp.case import LspCase



SHEBANG: str = "#!/usr/bin/env python3\n"
SOURCE: str  = "def f():\n    a = 1\n    return a\n"



class FileTypes(LspCase):
    """ Plugins go by a file's type, which can change when it's saved. """

    plugins  = ["tree_sitter", "code_fold", "lsp_manager", "python_lsp_client"]
    requires = [TREE_SITTER]

    def setUp(self):
        super(FileTypes, self).setUp()

        self.start_client("python", self.folder)

    def get_known(self) -> list[str]:
        """ The names of the files that the server knows of. """
        return sorted( Path(uri).name for uri in self.server.documents )

    def get_folds(self) -> list[int]:
        """ The lines that can be folded. """
        return sorted( getattr(self.app.view, "fold_start_set", ()) )

    def save(self, name: str = None, command: str = "save_file") -> int:
        """ Takes what's picked in the dialog, and returns how often that was asked. """
        file   = Gio.File.new_for_path( str(self.folder / name) ) if name else None
        dialog = mock.Mock(return_value = file)

        with mock.patch.dict( event_system.subscribers, { "save-file-dialog": [dialog] } ):
            self.app.view.command.exec(command)

        self.app.wait(300)
        return dialog.call_count

    def assert_python(self, *names: str):
        self.assertEqual(self.app.file.ftype, "python")
        self.assert_soon( self.get_known, sorted(names) )


    def test_empty_file(self):
        self.app.open( self.write("empty.py") )
        self.assert_python("empty.py")
        self.app.buffer.set_text(SOURCE)
        self.assert_soon(self.get_folds, [0])
        self.assertEqual(self.save(), 0)

    def test_new_file(self):
        self.app.buffer.set_text(SOURCE)
        self.assertEqual(self.app.file.ftype, "buffer")

        self.assertEqual(self.save("fresh.py"), 1)
        self.assert_python("fresh.py")
        self.assert_soon(self.get_folds, [0])
        self.assertEqual( self.app.buffer.get_language().get_id(), "python" )
        self.assertEqual(self.save(), 0)

    def test_saving_as_another_type(self):
        self.app.open( self.write("first.py", SOURCE) )
        self.assert_soon(self.get_folds, [0])

        self.save("notes.txt", "save_file_as")
        self.assertEqual(self.app.file.ftype, "plain")
        self.assert_soon(self.get_known, [])
        self.assertEqual( self.get_folds(), [] )

        self.save("again.py", "save_file_as")
        self.assert_python("again.py")
        self.assert_soon(self.get_folds, [0])

        self.save("moved.py", "save_file_as")
        self.assert_python("moved.py")

        self.assertEqual(self.save(None, "save_file_as"), 1)
        self.assert_python("moved.py")

    def test_script_without_an_extension(self):
        self.app.open( self.write("tool") )
        self.app.buffer.set_text(f"{SHEBANG}{SOURCE}")
        self.save()
        self.assert_python("tool")

        self.server.messages.clear()
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "y = 3\n" )
        self.save()
        self.assert_python("tool")

    def test_setting_it_by_hand(self):
        """ Plugins and the server follow at once. """
        self.app.open( self.write("odd.conf", SOURCE) )
        self.app.wait(200)
        self.assertEqual( (self.get_folds(), self.get_known()), ([], []) )

        self.app.view.command.exec_with_args("set_file_type", self.app.view, "python")
        self.assert_python("odd.conf")
        self.assert_soon(self.get_folds, [0])

        self.app.buffer.insert( self.app.buffer.get_end_iter(), "y = 3\n" )
        self.save()
        self.assert_python("odd.conf")

        self.app.view.command.exec_with_args("set_file_type", self.app.view, "sh")
        self.assertEqual(self.app.file.ftype, "shellscript")
        self.assert_soon(self.get_known, [])
        self.assert_soon(self.get_folds, [])

    def test_saving_keeps_it_open_on_the_server(self):
        self.app.open( self.write("script.py", f"{SHEBANG}{SOURCE}") )
        self.assert_python("script.py")
        self.server.messages.clear()
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "y = 3\n" )
        self.save()
        self.assertNotIn( "textDocument/didClose", self.server.get_methods() )

    def test_other_files(self):
        self.app.open( self.write("note.txt", "hi") )
        self.app.wait(200)
        self.assertEqual(self.app.file.ftype, "plain")
        self.assertEqual( self.get_known(), [] )

