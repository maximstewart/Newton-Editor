# Python imports
import os
from dataclasses import replace

# Lib imports

# Application imports
from ..dto import Frame, Variable, VariableCallbacks
from ..editor import Editor
from ..projects import Projects
from ..session import Session
from ..utils.file_opener import FileOpener
from ..utils.library_files import LibraryFiles
from ..widgets.debugger_panel import DebuggerPanel



class Inspector:
    """ Shows what a stopped program is doing: calls, variables, and watches. """

    def __init__(self, panel: DebuggerPanel, editor: Editor, file_opener: FileOpener):
        super(Inspector, self).__init__()

        self._panel: DebuggerPanel    = panel
        self._editor: Editor          = editor
        self._file_opener: FileOpener = file_opener
        self._projects: Projects      = None
        self._libraries: LibraryFiles = None
        self._session: Session        = None
        self._frame: Frame            = None
        # Note: The one that shows the frame, if any does.
        self._buffer                  = None
        self._result: Variable        = None

        self._setup_signals()


    def _setup_signals(self):
        self._panel.frames_list.set_callbacks(self._show_frame, self._on_select_thread)
        self._panel.evaluate_bar.set_callbacks(self._evaluate, self._watch)
        self._panel.variables_tree.set_callbacks(
            VariableCallbacks(
                get_variables = self._get_variables,
                evaluate      = self._evaluate_watch,
                set_value     = self._set_value,
                on_watch      = self._watch,
                on_unwatch    = self._unwatch
            )
        )

        self.clear()

    def set_libraries(self, libraries: LibraryFiles):
        self._libraries = libraries

    def set_projects(self, projects: Projects):
        self._projects = projects

    def set_session(self, session: Session):
        self._session = session

    def show(self):
        """ To be called once the calls of the stopped program are known. """
        frames       = self._session.frames
        selected     = self._get_first(frames)
        self._result = None

        self._panel.frames_list.show_threads(self._session.threads, self._session.thread_id)
        self._panel.frames_list.show_frames(frames, selected)

        if not selected:
            self.clear()
            return

        self._show_frame(selected)

    def clear(self):
        """ While the program runs, there is nothing to look into. """
        self._frame  = None
        self._buffer = None
        self._result = None

        self._editor.clear()
        self._panel.frames_list.clear()
        self._panel.variables_tree.clear()
        self._panel.evaluate_bar.set_sensitive(False)

    def _get_first(self, frames: list[Frame]) -> Frame:
        """ The latest call in the user's code, unless a step went into a library. """
        latest = next( iter(frames), None )
        if latest and latest.address and self._session.is_after_step(): return latest

        return next( (frame for frame in frames if os.path.isfile(frame.path)), latest )

    def _show_frame(self, frame: Frame):
        self._frame  = frame
        self._buffer = None
        self._editor.clear()

        if frame.path and self._file_opener.open(frame):
            self._show_line( self._file_opener.get_file(frame.path).buffer )
        elif frame.address:
            self._show_library(frame)

        self._panel.evaluate_bar.set_sensitive(True)
        self._refresh()

    def _show_line(self, buffer):
        self._buffer = buffer
        self._editor.show_line(buffer, self._frame.line)

    def _show_library(self, frame: Frame):
        def on_text(text: str, error: str):
            # Note: The program has run since, but what's shown stays for a moment.
            if not any(frame is item for item in self._session.frames): return
            # Note: Something else can be shown by now.
            if not frame is self._frame:
                if self._frame: self._panel.toolbar.show_message(self._session.message)
                return

            if not text:
                reason = error or "There is none"
                self._panel.toolbar.show_message(f"Couldn't get the source: {reason}")
                return

            self._panel.toolbar.show_message(self._session.message)
            self._libraries.add(frame, text)
            self._open_library(frame)
            self._refresh()

        if self._libraries.is_loaded(frame.address):
            self._open_library(frame)
            return

        # Note: It can have to be downloaded first.
        self._panel.toolbar.show_message(f"Getting the source of '{frame.source_name}'...")
        self._session.adapter.handler.get_source(frame.address, on_text)

    def _open_library(self, frame: Frame):
        buffer      = self._libraries.get_buffer(frame.address)
        has_lines   = self._session.adapter.get("has_same_lines", lambda text: True)
        is_matching = has_lines( buffer.get_text(*buffer.get_bounds(), True) )

        self._libraries.open(frame if is_matching else replace(frame, line = 0))
        if is_matching:
            self._show_line(buffer)
            return

        self._panel.toolbar.show_message(
            f"The lines of '{frame.source_name}' aren't known, as it had to be decompiled"
        )

    def _refresh(self):
        self._session.lookup.get_scopes(self._frame, self._on_scopes)

    def _on_scopes(self, scopes: list[Variable]):
        # Note: Not every server tells which ones are local.
        groups = [ scope for scope in scopes if scope.is_local ] \
                    or [ scope for scope in scopes if not scope.is_expensive ][:1]
        if self._buffer and groups: self._load_inline_values(self._buffer, groups)

        self._panel.variables_tree.show_scopes(
            scopes, self._projects.current.watches, self._result
        )

    def _load_inline_values(self, buffer, scopes: list[Variable]):
        frame     = self._frame
        variables = []
        waiting   = len(scopes)

        def on_variables(loaded: list[Variable]):
            nonlocal waiting

            waiting -= 1
            variables.extend(loaded)
            if waiting or not frame is self._frame: return

            self._editor.show_values(buffer, frame, variables)

        for scope in scopes:
            self._session.lookup.get_variables(scope.reference, on_variables)

    def _get_variables(self, reference: int, on_variables: callable):
        self._session.lookup.get_variables(reference, on_variables)

    def _evaluate_watch(self, expression: str, on_variable: callable):
        self._session.lookup.evaluate(expression, "watch", on_variable)

    def _evaluate(self, expression: str):
        frame = self._frame

        def on_variable(variable: Variable):
            if not frame is self._frame: return

            self._result       = variable
            # Note: Statements don't have a value.
            if not variable.reference: self._result.value = variable.value or "Done"
            # Note: It could have changed something.
            self._refresh()

        context = self._session.adapter.get("evaluate_context", "repl")
        self._session.lookup.evaluate(expression, context, on_variable)

    def _watch(self, expression: str):
        self._projects.watch(expression)
        if self._frame: self._refresh()

    def _unwatch(self, expression: str):
        self._projects.unwatch(expression)
        if self._frame: self._refresh()

    def _set_value(self, variable: Variable, value: str):
        if not self._session.lookup.can_set(variable):
            self._panel.toolbar.show_message("This debugger can't change that value")
            return

        def on_done(error: str):
            if error: self._panel.toolbar.show_message(f"Couldn't change the value: {error}")
            self._refresh()

        self._session.lookup.set_value(variable, value, on_done)

    def _on_select_thread(self, thread_id: int):
        self._session.select_thread(thread_id)
