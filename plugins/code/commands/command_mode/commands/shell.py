# Python imports
from functools import partial

# Lib imports

# Application imports
from ..dto import ModeRequest, ShellResult
from ..shell import ShellProcess
from ..substitution import TextLines
from ..utils.buffer_edits import get_text, is_editable
from ..widgets import OutputList
from .lines import change_lines, count_lines, get_range



MAX_ERRORS: int = 20



class Shell:
    """ Runs a shell command, and shows its output or puts it in place of lines. """

    def __init__(self, output: OutputList, get_root: callable):
        super(Shell, self).__init__()

        self._output: OutputList    = output
        self._get_root: callable    = get_root
        self._process: ShellProcess = None


    def run(self, request: ModeRequest):
        if not request.args:
            request.fail("The command is missing: !ls")
        elif request.lines:
            self._filter(request)
        else:
            process = ShellProcess( request.args, self._get_root() )
            process.set_callbacks( self._output.add_messages, partial(self._on_listed, request) )
            self._start(request, process)

    def stop(self) -> bool:
        """ Returns False if there is nothing to stop. """
        if not self._process: return False

        self._process.stop()
        self._process = None

        return True

    def _start(self, request: ModeRequest, process: ShellProcess):
        try:
            process.start()
        except OSError as e:
            request.fail(f"Couldn't start it: {e}")
            return

        self._process = process

    def _on_listed(self, request: ModeRequest, result: ShellResult):
        self._process = None
        if result.code: request.fail( self._describe(result.code) )

    def _describe(self, code: int) -> str:
        return f"Ended by signal {-code}" if code < 0 else f"Exit code {code}"

    def _filter(self, request: ModeRequest):
        buffer = request.view.get_buffer()
        text   = get_text(buffer)
        lines  = TextLines(text)
        found  = get_range(request, lines)
        if not found: return

        if not is_editable(buffer):
            request.fail("The file is read-only")
            return

        first, last = found
        given       = "".join( f"{line}\n" for line in lines.texts[first:last + 1] )

        def on_done(result: ShellResult):
            self._process = None
            if not self._check(request, result): return

            if not request.view.get_buffer() == buffer or not get_text(buffer) == text:
                request.fail("Nothing was replaced, as the text was changed meanwhile")
                return

            texts = self._to_texts(result.output)
            if texts is None:
                request.fail("Nothing was replaced, as the output isn't UTF-8 text")
                return

            edits = lines.get_replace(first, last, texts)
            if edits and not change_lines(request, edits, first): return

            request.show(
                f"Replaced {count_lines(last - first + 1)} with {count_lines( len(texts) )}"
            )

        process = ShellProcess( request.args, self._get_root(), given )
        process.set_callbacks(None, on_done)
        self._start(request, process)

    def _check(self, request: ModeRequest, result: ShellResult) -> bool:
        for line in result.errors.splitlines()[:MAX_ERRORS]: request.fail(line)

        reason = ""
        if result.output is None: reason = "it has too much output"
        elif result.code:         reason = self._describe(result.code)

        if not reason: return True

        request.fail(f"Nothing was replaced: {reason}")
        return False

    def _to_texts(self, output: bytes) -> list[str]:
        """ Returns None if it isn't a text. """
        if b"\0" in output: return None

        try:
            return TextLines( output.decode() ).texts if output else []
        except UnicodeDecodeError:
            return None
