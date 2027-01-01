# Python imports

# Lib imports

# Application imports
from ..harness.cases import NewtonCase
from ..harness.pause_watch import PauseWatch
from ..harness.requirements import RIPGREP
from .case import TelescopeMixin



FOLDERS: int         = 100
FILES: int           = 500
# Note: In seconds. Much more than it takes here, as the computer could be busy.
LONGEST_PAUSE: float = 1



class BigProject(TelescopeMixin, NewtonCase):
    plugins  = ["telescope", "telescope_files", "telescope_ripgrep"]
    requires = [RIPGREP]

    def test_searching(self):
        self.addCleanup(self.hide)
        self.write_project({
            f"dir{i:02}/deeper/some_file_{i * FILES + j:05}.py": "common\n" if j < 20 else ""
            for i in range(FOLDERS) for j in range(FILES)
        })
        self.app.open( self.write("top.py") )

        with PauseWatch() as watch:
            self.show("files")
            self.assert_status("50001 results, showing 1000")

            for query in ["f", "file49", "sf 123"]:
                self.find(query)
                self.app.wait(300)

            self.find("top")
            self.assert_soon( lambda: self.get_labels()[:1], ["top.py"] )

            self.show("text", "common")
            self.assert_status("1000+ results")

        self.assertEqual( len( self.get_rows() ), 1000 )
        self.assertLess(watch.longest, LONGEST_PAUSE)
