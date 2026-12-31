# Python imports
import re

# Lib imports

# Application imports
from ..dto import ChangeResult, FileChange, ModeRequest
from ..project import FileChanger, ProjectScan, ScanResult
from ..prompts import ProjectPrompt
from ..substitution import Substitution, SubstitutionException
from ..utils.buffer_edits import get_text
from ..widgets import OutputList



# Note: Files to look in can come before the 's'.
ARGUMENTS       = re.compile(r"(?P<globs>(?:\S+\s+)*?)s(?P<text>[^\w\s\\].*)", re.DOTALL)
MAX_SHOWN: int  = 1000
MAX_FAILED: int = 20



class ProjectSubstitute:
    """ Replaces text in all files of the project, once the user has seen what changes. """

    def __init__(self, output: OutputList, changer: FileChanger):
        super(ProjectSubstitute, self).__init__()

        self._output: OutputList       = output
        self._changer: FileChanger     = changer
        self._ask: callable            = None
        self._get_root: callable       = None
        self._scan: ProjectScan        = None
        # Note: What takes back the last replace.
        self._undo: list[FileChange]   = []


    def set_callbacks(self, ask: callable, get_root: callable):
        """ 'ask' shows a prompt, and 'get_root' returns the project's folder. """
        self._ask      = ask
        self._get_root = get_root

    def run(self, request: ModeRequest):
        if self._changer.is_busy:
            request.fail("Files are still being changed")
            return

        if request.args.strip() == "undo":
            self._run_undo(request)
            return

        match = ARGUMENTS.fullmatch(request.args)
        if not match:
            request.fail("It has to look like: P s/old/new/g, P *.py s/old/new/g, or P undo")
            return

        try:
            substitution = Substitution(match["text"])
        except SubstitutionException as e:
            request.fail( str(e) )
            return

        if substitution.is_confirming:
            request.fail("The flag c only works in the current file")
            return

        self._start(request, match)

    def stop(self):
        """ Returns False if there is nothing to stop. """
        if not self._scan: return False

        self._scan.stop()
        self._scan = None

        return True

    def _start(self, request: ModeRequest, match: re.Match):
        root = self._get_root()
        if not root:
            request.fail("No folder to search, save the file first")
            return

        opened = {
            path: get_text(file.buffer) for path, file in self._changer.get_opened().items()
        }
        options = {
            "root":   root,
            "globs":  match["globs"].split(),
            "text":   match["text"],
            "opened": opened
        }

        request.show(f"Searching in {root}")
        self._scan = ProjectScan(
            options, lambda result: self._on_found(request, root, result)
        )

    def _on_found(self, request: ModeRequest, root: str, result: ScanResult):
        self._scan = None

        if result.error:
            request.fail(result.error)
            return

        self._show_lines(root, result)

        if result.skipped:
            request.show(
                f"Not searched, as they aren't UTF-8 or can't be read: {result.skipped}"
            )

        if not result.files:
            request.show("Nothing to replace")
            return

        self._ask( ProjectPrompt(request, result.files, self._apply) )

    def _show_lines(self, root: str, result: ScanResult):
        shown = []
        total = sum( len(changes) for changes in result.lines )

        for file, changes in zip(result.files, result.lines):
            for change in changes[:MAX_SHOWN - len(shown)]:
                shown.append( (file.path, change) )

        self._output.add_changes(root, shown)
        if total > len(shown):
            self._output.add_message(f"... and {total - len(shown)} more lines")

    def _apply(self, request: ModeRequest, files: list[FileChange]):
        def on_done(result: ChangeResult):
            self._undo = [ change.get_reverse() for change in result.done ]
            self._show_result(request, "Replaced", result)
            if result.done: request.show("':P undo' takes it back")

        self._changer.change(files, on_done)

    def _run_undo(self, request: ModeRequest):
        if not self._undo:
            request.show("There is nothing to undo")
            return

        def on_done(result: ChangeResult):
            self._undo = []
            self._show_result(request, "Took back", result)

        self._changer.change(self._undo, on_done)

    def _show_result(self, request: ModeRequest, action: str, result: ChangeResult):
        # Note: Replacing much of the file that's shown would leave it at the top.
        request.view.scroll_mark_onscreen( request.view.get_buffer().get_insert() )

        count = sum( len(change.edits) for change in result.done )
        files = f"{len(result.done)} file{'' if len(result.done) == 1 else 's'}"

        request.show(f"{action} {count} in {files}")

        for path, reason in result.failed[:MAX_FAILED]:
            request.fail(f"Left alone: {path}, {reason}")

        if len(result.failed) > MAX_FAILED:
            request.fail(f"... and {len(result.failed) - MAX_FAILED} more")
