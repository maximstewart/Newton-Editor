# Python imports
from pathlib import Path

# Lib imports

# Application imports
from ..harness.app import get_text



class TelescopeMixin:
    """ What tests need for working with Telescope. """

    @property
    def telescope(self):
        return self.app.get_plugin("telescope").telescope

    @property
    def mode(self) -> str:
        """ Empty if it isn't open. """
        return self.telescope._mode.name if self.telescope.is_visible() else ""

    @property
    def query(self) -> str:
        return self.telescope.search_entry.get_query()

    def get_status(self) -> str:
        return self.telescope.search_entry.status_lbl.get_text()

    def get_rows(self) -> list[tuple[str, str]]:
        """ The label and detail of each result. """
        return [ (row[0], row[1]) for row in self.telescope.result_list.store ]

    def get_labels(self) -> list[str]:
        return [ label for label, _ in self.get_rows() ]

    def get_preview(self) -> str:
        return get_text(self.telescope.preview.buffer)

    def hide(self):
        if self.app.get_plugin("telescope"): self.telescope.hide()

    def toggle(self, mode: str):
        """ As with its key. """
        self.app.view.command.exec_with_args(f"telescope_{mode}", self.app.view, "")
        self.app.wait(50)
        self.app.step()

    def show(self, mode: str, query: str = ""):
        self.hide()
        self.telescope.search_entry.entry.set_text(query)
        self.toggle(mode)

    def find(self, query: str):
        self.telescope.search_entry.entry.set_text(query)
        self.app.step()

    def activate(self):
        """ As with Enter, on what's selected. """
        self.telescope.activate_selected()
        self.app.wait(100)
        self.app.step()

    def assert_labels(self, *labels: str):
        """ In any order. """
        self.assert_soon( lambda: sorted( self.get_labels() ), sorted(labels) )

    def assert_status(self, text: str):
        self.assert_soon(self.get_status, text)

    def assert_opened(self, path: Path, line: int = None):
        self.assertEqual( self.app.file.fpath, str(path) )
        self.assertFalse( self.telescope.is_visible() )
        if not line is None: self.assertEqual(self.app.cursor[0], line)
