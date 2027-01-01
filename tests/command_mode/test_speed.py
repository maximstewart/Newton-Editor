# Python imports

# Lib imports

# Application imports
from ..harness.pause_watch import PauseWatch
from ..harness.requirements import RIPGREP, TREE_SITTER
from .case import CommandModeCase



COUNT: int           = 20000
# Note: In seconds. Much more than it takes here, as the computer could be busy.
LONGEST_PAUSE: float = 1



class Speed(CommandModeCase):
    plugins  = ["python_debugger", "debugger", "tree_sitter", "code_fold", "command_mode"]
    requires = [RIPGREP, TREE_SITTER]

    def run_watched(self, command: str, seconds: float = 40):
        with PauseWatch() as watch: self.run_command(command, seconds)
        self.assertLess(watch.longest, LONGEST_PAUSE, command)


    def test_many_files(self):
        """ In a quarter of them there is something to replace. """
        content = "def name(a, b):\n    return a + b\n\n" * 30
        self.write_project({
            f"d{i // 200}/f{i}.py": content + ("" if i % 4 else "target = 1\n")
            for i in range(COUNT)
        })
        self.app.open(self.folder / "d0" / "f0.py")
        path = self.folder / "d1" / "f200.py"

        self.run_watched("P s/target/aim/g")
        self.assertIn("5000 in 5000", self.prompt)
        self.run_watched("")
        self.assertTrue( path.read_text().endswith("aim = 1\n") )
        self.run_watched("P undo")
        self.assertTrue( path.read_text().endswith("target = 1\n") )

    def test_many_lines(self):
        text = "\n".join(f"line {i} foo bar foo" for i in range(COUNT))
        self.app.set_text(text)
        self.run_command("%s/foo/baz/g")
        self.assert_one_undo( text, text.replace("foo", "baz") )

    def test_big_filter(self):
        text = "\n".join(f"é{i}" for i in range(COUNT * 5))
        self.app.set_text(text)
        self.run_command("%!cat; echo end")
        self.assertTrue(self.app.text == f"{text}\nend")
