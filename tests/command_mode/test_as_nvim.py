# Python imports
import subprocess

# Lib imports

# Application imports
from ..harness.requirements import NEOVIM
from .case import CommandModeCase



TEXTS: list[str]      = [
    "a\nb\nc\n", "a\nb\nc", "", "x", "x\n", "\n\n",
    "b 10\na 9\n\nc -3\nb 10\nA 2\nfoo\nä 1\nb 010\n\tz\n😀 5",
    "one foo\ntwo\nfoo foo\nthree\n\nfour foo",
    "b\nb\na\na\nB\nA\n",
    "10\n9\n9\nx\n1\ny\n-5\n"
]

DELETES: list[str]    = [
    "d", "%d", "1d", "2d", "$d", "2,3d", "1,2d", ".,$d", "$-1d", ".+1d", "1,.+1d"
]
MOVES: list[str]      = [
    "1m2", "1m$", "$m0", "2m0", "2m1", "2m3", "1,2m$", "2,3m0", "2m+1", "2m-2",
    "1t.", "1t$", "$t0", "%t$", "2,3t0", "2t2", "1,2t1"
]
SORTS: list[str]      = [
    "sort", "sort!", "sort n", "sort! n", "sort u", "sort n u", "sort! u", "sort! nu",
    "sort i", "sort iu", "sort! iu", "2,5sort", "2,$sort! n"
]
MATCHES: list[str]    = [
    "g/foo/d", "v/foo/d", "g!/foo/d", "g/./d", "v/./d", "g/^$/d", "g/b/d", "2,4g/o/d",
    "g/foo/s/o/0/", "g/foo/s/o/0/g", "v/foo/s/^/> /", "g#foo#s#o#/#g"
]
REPLACES: list[str]   = [ "%s/$/;/", "%s/^/- /", "$s/$/!/", "%s/ / /g", "s/o/ " ]
FILTERS: list[str]    = [
    "%!sort", "%!cat", "%!tac", "2,3!tac", "%!true", "1!echo hi", "$!echo hi",
    ".!printf x", "%!wc -l", "2,3!cat; echo more"
]

# Note: These commands notice that the last line gets a line end, which nvim leaves out
#       if the file has none.
NOTICE_END: list[str] = [ "%!tac", "2,3!tac", "%!wc -l", "2,3!cat; echo more" ]
# Note: As Gtk does, Newton has an empty last line after the last line end, and nvim
#       doesn't. In these texts, the commands get there.
SHORT: list[str]      = [ "x", "x\n", "\n\n" ]
GET_THERE: list[str]  = [
    "2,3d", "1,2d", "1,.+1d", "$-1d", "2,3t0", "1,2t1", "2,3!cat; echo more"
]



def _is_comparable(text: str, command: str) -> bool:
    if command in NOTICE_END and not text.endswith("\n"): return False
    return not (text in SHORT and command in GET_THERE)

def _is_same(text: str, wanted: str, got: str) -> bool:
    # Note: A file without lines has a line end in nvim.
    if wanted == "\n" and not got: return True
    return wanted == got or ( not text and wanted.rstrip("\n") == got.rstrip("\n") )



class AsNvim(CommandModeCase):
    """ Runs each command on each text, from the first two lines, in nvim and in Newton. """

    requires = [NEOVIM]

    def _run_in_nvim(self, cases: list[tuple[str, str, int]]) -> list[str]:
        script = [ "set nofixeol noswapfile hidden", "set fileformats=unix" ]
        paths  = []

        for i, (text, command, line) in enumerate(cases):
            path = self.write(f"case_{i}", text)
            paths.append(path)
            script += [
                f"silent! edit! {path}", f"silent! {line}",
                f"silent! {command}", "silent! write!"
            ]

        script_path = self.write( "run.vim", "\n".join([ *script, "qa!" ]) )
        subprocess.run(
            [ "nvim", "--clean", "--headless", "-S", str(script_path) ],
            stdin = subprocess.DEVNULL, capture_output = True, timeout = 60, check = True
        )

        return [ path.read_bytes().decode() for path in paths ]

    def _compare(self, commands: list[str]):
        cases = [
            (text, command, line)
            for text in TEXTS for command in commands for line in (1, 2)
            if _is_comparable(text, command) and line <= max( 1, len( text.splitlines() ) )
        ]

        for (text, command, line), wanted in zip( cases, self._run_in_nvim(cases) ):
            with self.subTest(text = text, command = command, line = line):
                self.app.set_text(text)
                self.app.set_cursor(line - 1)
                self.start(command)
                self.app.wait_for(lambda: not self.is_busy, command)

                got = self.app.text
                self.assertTrue(
                    _is_same(text, wanted, got), f"nvim: {wanted!r}, Newton: {got!r}"
                )

                if not got == text:
                    self.undo()
                    self.assert_text(text)


    def test_deleting(self):
        self._compare(DELETES)

    def test_moving_and_copying(self):
        self._compare(MOVES)

    def test_sorting(self):
        self._compare(SORTS)

    def test_lines_that_match(self):
        self._compare(MATCHES)

    def test_replacing(self):
        self._compare(REPLACES)

    def test_filtering(self):
        self._compare(FILTERS)
