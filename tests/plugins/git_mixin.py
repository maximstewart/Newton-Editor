# Python imports
import os
import subprocess

from pathlib import Path

# Lib imports

# Application imports
from ..harness.app import get_text



ALICE: str = "Alice Smith"
BOB: str   = "Bob"



class GitMixin:
    """ Real repositories for tests of the plugins for git. """

    def git(
        self, *args: str,
        author: str = ALICE, time: str = "2026-03-21T14:16:00", text: str = None
    ) -> str:
        """ The text is for its input. """
        process = subprocess.run(
            ["git", *args],
            cwd = self.folder, check = True, capture_output = True, text = True, input = text,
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



class GitBlameMixin(GitMixin):
    """ What tests need for working with the 'git_blame' plugin. """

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



class GitSpecterMixin(GitMixin):
    """ What tests need for working with the 'git_specter' plugin. """

    @property
    def specter(self):
        return self.app.get_plugin("git_specter").specter

    @property
    def view(self):
        return self.specter.diff_view

    def get_titles(self) -> list[str]:
        """ The first lines of the messages that are listed. """
        return [ row[2].get_title() for row in self.specter.commit_list.store ]

    def get_side(self, side) -> list[str]:
        """ The lines with their numbers and signs, as they're shown. """
        lines = get_text(side.buffer).split("\n")[:-1]
        return [ f"{side.numbers.get_line_text(i)}|{line}" for i, line in enumerate(lines) ]

    def get_sides(self) -> tuple[list[str], list[str]]:
        return self.get_side(self.view.left), self.get_side(self.view.right)

    def get_status(self) -> str:
        """ Empty if a diff is shown. """
        label = self.specter.status_lbl
        return label.get_text() if label.get_visible() else ""

    def get_top_line(self, side) -> int:
        """ The first one that's visible. """
        return side.get_line_at_y( side.get_visible_rect().y )[0].get_line()

    def toggle(self):
        self.app.view.command.exec("toggle_git_specter")
        self.app.step()

    def hide(self):
        if self.app.get_plugin("git_specter"): self.specter.hide()

    def open_specter(self, *titles: str):
        """ Waits until these are listed. """
        self.toggle()
        self.assertTrue( self.specter.is_visible() )
        self.assert_soon( self.get_titles, list(titles) )
