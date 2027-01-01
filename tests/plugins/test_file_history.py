# Python imports
import json

from pathlib import Path

# Lib imports

# Application imports
from ..harness.cases import NewtonCase



class FileHistory(NewtonCase):
    plugins = ["file_history"]

    def setUp(self):
        super(FileHistory, self).setUp()

        self.saved = Path.home() / ".config" / "newton" / "file_history.json"
        self.first, self.second = [ str( self.write(name) ) for name in ("a b.py", "b.py") ]
        self.missing = str(self.folder / "gone.py")
        self.reload([])

    @property
    def history(self):
        return self.app.get_plugin("file_history").history

    def reload(self, content: list[str] | str):
        """ As if Newton was started with this in the file. """
        self.app.unload_plugin("file_history")
        self.saved.write_text( content if isinstance(content, str) else json.dumps(content) )
        self.app.load_plugin("file_history")

    def get_saved(self) -> list[str]:
        return json.loads( self.saved.read_text() )

    def reopen(self):
        self.app.view.command.exec_with_args("file_history_pop", self.app.view, "T")
        self.app.wait(100)


    def test_reopening_after_a_restart(self):
        self.reload([ self.first, self.missing, self.second, self.missing ])
        for path in [self.second, self.first]:
            self.reopen()
            self.assertEqual(self.app.file.fpath, path)

        self.assertNotIn( self.first, self.get_saved() )
        self.assertNotIn( self.second, self.get_saved() )

    def test_closing_adds_to_it(self):
        self.app.open(self.first)
        self.app.view.command.exec("close_file")
        self.app.wait(50)
        self.assertEqual( self.get_saved()[-1], self.first )

    def test_limit(self):
        for i in range(40): self.history.add(f"/{i}")
        self.assertEqual( self.get_saved(), [ f"/{i}" for i in range(10, 40) ] )

        self.history.add("/20")
        self.assertEqual( self.get_saved().count("/20"), 1 )
        self.assertEqual( self.get_saved()[-1], "/20" )

    def test_broken_file(self):
        self.reload("{broken")
        self.assertEqual( self.history.get_all(), [] )
        self.history.add(self.first)
        self.assertEqual( self.get_saved(), [self.first] )
