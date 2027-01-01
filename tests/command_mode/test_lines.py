# Python imports

# Lib imports

# Application imports
from .case import CommandModeCase



class Lines(CommandModeCase):
    """ How each command changes the text is compared with nvim in 'test_as_nvim'. """

    plugins = ["python_debugger", "debugger", "command_mode"]

    def test_errors(self):
        self.app.set_text("foo a\nbar foo foo\nx\nFoo\n")
        # Note: The last one, as if the cursor is there.
        self.app.set_cursor(0)

        for command, message in [
            ( "d 3",      "Lines go" ),
            ( "9,10d",    "aren't that many" ),
            ( "5d",       "after the last line" ),
            ( "m",        "missing" ),
            ( "1m 99",    "aren't that many" ),
            ( "1,3m2",    "into themselves" ),
            ( "sort x",   "look like" ),
            ( "g/a/",     "look like" ),
            ( "g/a/p",    "look like" ),
            ( "g/(/d",    "valid regex" )
        ]:
            with self.subTest(command = command): self.assert_error(command, message)

        self.run_command("g/zzz/d")
        self.assert_says("No lines")

    def test_read_only_text(self):
        self.app.set_text("foo\nbar\nfoo")
        buffer = self.app.buffer
        tag    = buffer.create_tag(None, editable = False)
        buffer.apply_tag(tag, *buffer.get_bounds())

        for command in [
            "%s/o/0/", "d", "1m2", "1t2", "sort", "g/foo/d", "g/foo/s/o/0/", "%!sort"
        ]:
            with self.subTest(command = command):
                self.assert_error(command, "The file is read-only")

    def test_windows_line_ends(self):
        self.app.set_text("b\r\na\r\n")
        self.run_command("sort")
        self.assert_text("a\r\nb\r\n")

        self.run_command("%!cat; echo c")
        self.assert_text("a\r\nb\r\nc\r\n")

    def test_byte_order_mark(self):
        self.app.set_text("\ufeffb\na")
        self.run_command("sort")
        self.assert_text("\ufeffa\nb")

        self.run_command("g/^a/d")
        self.assert_text("\ufeffb")

    def test_asking_in_lines_that_match(self):
        self.app.set_text("a a\nb a\na")
        self.run_command("g/b/s/a/X/gc")
        self.press("y")
        self.assert_text("a a\nb X\na")

    def test_breakpoints_move_along(self):
        self.app.open( self.write( "lines.py", "\n".join(f"l{i}" for i in range(12)) ) )
        breakpoints = self.app.get_plugin("debugger").debugger.breakpoints
        for line in (4, 9): breakpoints.toggle(self.app.buffer, line)

        for command, lines in [ ("1,2d", [2, 7]), ("1m5", [1, 7]), ("$t0", [2, 8]) ]:
            self.run_command(command)
            self.app.wait(50)
            self.assertEqual(
                sorted(item[-1].line for item in breakpoints.get_all()), lines, command
            )



class Search(CommandModeCase):
    def setUp(self):
        super(Search, self).setUp()

        self.app.set_text("foo a\nbar foo foo\nx\nFoo\n")

    def assert_found(self, line: int, column: int, text: str = "foo"):
        start, end = self.app.buffer.get_selection_bounds()
        self.assertEqual(
            ( start.get_line(), start.get_line_offset(), start.get_text(end) ),
            ( line, column, text )
        )


    def test_next_and_previous(self):
        for command, place in [
            ( "/foo",  (1, 4) ),
            ( "/",     (1, 8) ),
            ( "/",     (0, 0) ),
            ( "/",     (1, 4) ),
            ( "?",     (0, 0) ),
            ( "?foo?", (1, 8) )
        ]:
            self.run_command(command)
            self.assert_found(*place)

    def test_spaces_count(self):
        self.run_command("/ foo")
        self.assert_found(1, 3, " foo")
        self.run_command("/foo ")
        self.assertTrue(
            self.app.buffer.get_text(*self.app.buffer.get_selection_bounds(), True) == "foo "
        )

    def test_nothing_found(self):
        for command in ["/a b", r"/a\/b"]:
            self.run_command(command)
            self.assert_says("Not found")

    def test_errors(self):
        self.assert_error("/(", "valid regex")
        self.assert_error("/foo/x", "Not known")
