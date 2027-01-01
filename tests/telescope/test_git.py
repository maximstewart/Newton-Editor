# Python imports
import os
import subprocess

from unittest import mock

# Lib imports

# Application imports
from ..harness.cases import NewtonCase
from ..harness.requirements import GIT
from .case import TelescopeMixin



CONFIG: list[str] = [ "user.name=t", "user.email=t@t", "commit.gpgsign=false" ]



class Changed(TelescopeMixin, NewtonCase):
    plugins  = ["telescope", "telescope_git"]
    requires = [GIT]

    def setUp(self):
        super(Changed, self).setUp()

        self.addCleanup(self.hide)
        for name in ["same.py", "chang ż.py", "old name.py", "deleted.py"]:
            self.write(name, f"1\n2\n3\n4\n{name}\n")

        self.app.open(self.folder / "same.py")

    def run_git(self, *args: str):
        options = [ part for option in CONFIG for part in ("-c", option) ]
        subprocess.run(
            [ "git", "-C", str(self.folder), *options, *args ], capture_output = True, check = True
        )

    def commit(self):
        self.run_git("init")
        self.run_git("add", ".")
        self.run_git("commit", "-m", "first")


    def test_changes(self):
        self.commit()
        self.write("chang ż.py", "2\n")
        self.run_git("mv", "old name.py", "new name.py")
        (self.folder / "deleted.py").unlink()
        self.write("new folder/untracked.py")
        self.write("added.py", "q\n")
        self.run_git("add", "added.py")

        self.show("git")
        self.assert_soon( lambda: sorted( self.get_rows() ), [
            ( "added.py",                "New" ),
            ( "chang ż.py",              "Changed" ),
            ( "new folder/untracked.py", "New, untracked" ),
            ( "new name.py",             "Renamed" )
        ] )

        self.find("chang")
        self.assert_labels("chang ż.py")
        self.activate()
        self.assert_opened(self.folder / "chang ż.py")

    def test_no_repository(self):
        self.show("git")
        self.assert_status("Not a git repository")

    def test_without_git(self):
        with mock.patch.dict( os.environ, { "PATH": "/nope" } ):
            self.show("git")
            self.assert_status("Needs git, which isn't installed")
