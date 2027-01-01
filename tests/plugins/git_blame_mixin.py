# Python imports
import os
import subprocess

from pathlib import Path

# Lib imports

# Application imports



ALICE: str = "Alice Smith"
BOB: str   = "Bob"



class GitBlameMixin:
    """ Helpers for tests with the 'git_blame' plugin, and real repositories. """

    def git(self, *args: str, author: str = ALICE, time: str = "2026-03-21T14:16:00") -> str:
        process = subprocess.run(
            ["git", *args],
            cwd = self.folder, check = True, capture_output = True, text = True,
            env = {
                **os.environ,
                "GIT_AUTHOR_NAME": author,    "GIT_AUTHOR_EMAIL": "a@example.com",
                "GIT_AUTHOR_DATE": time,      "GIT_COMMITTER_DATE": "2026-05-05T05:05:05",
                "GIT_COMMITTER_NAME": "Else", "GIT_COMMITTER_EMAIL": "c@example.com"
            }
        )
        return process.stdout.strip()

    def commit(self, name: str, content: str, message: str = "Change it", **fields) -> Path:
        path = self.write(name, content)
        self.git("add", "--all")
        self.git("commit", "-m", message, **fields)

        return path

    @property
    def blame(self):
        return self.app.get_plugin("git_blame").git_blame

    def get_column(self, view = None):
        return self.blame._columns.get(view or self.app.view)

    def get_shown(self, view = None) -> list[str]:
        """ The text of each line in the gutter, or None if it's hidden. """
        view   = view or self.app.view
        column = self.get_column(view)
        if not column or not column.get_visible(): return None

        return [
            " ".join( column.get_line_text(line).split() )
            for line in range( view.get_buffer().get_line_count() )
        ]
