# Python imports

# Lib imports

# Application imports
from .case import CommandModeCase



TEXT: str = "foo foo\nfoo\n\tbar é😀 foo\nlast"



class Replace(CommandModeCase):
    def setUp(self):
        super(Replace, self).setUp()

        self.app.set_text(TEXT)


    def test_first_in_line(self):
        self.run_command("s/foo/X/")
        self.assert_one_undo(TEXT, "X foo\nfoo\n\tbar é😀 foo\nlast")
        self.assertEqual(self.messages, [":s/foo/X/", "Replaced 1 in 1 line"])

    def test_whole_file(self):
        self.run_command("%s/foo/Y/g")
        self.assertEqual(self.app.cursor, (2, 0))
        self.assert_one_undo(TEXT, "Y Y\nY\n\tbar é😀 Y\nlast")

    def test_ranges(self):
        for command, text in [
            ( ":2,3s/foo/Z/",       "foo foo\nZ\n\tbar é😀 Z\nlast" ),
            ( ".+1,$s/a/A/",        "foo foo\nfoo\n\tbAr é😀 foo\nlAst" ),
            ( "$s/last/end/",       "foo foo\nfoo\n\tbar é😀 foo\nend" ),
            ( "%s#FOO#Z#gi",        "Z Z\nZ\n\tbar é😀 Z\nlast" ),
            ( r"1s/(f)(oo)/\2\1/g", "oof oof\nfoo\n\tbar é😀 foo\nlast" )
        ]:
            with self.subTest(command = command):
                self.app.set_text(TEXT)
                self.run_command(command)
                self.assert_text(text)

    def test_selected_lines(self):
        self.leave()
        self.app.set_text("a\na\na\na")
        self.app.select(2, 6)
        self.toggle()
        self.assertEqual(self.line, "'<,'>")

        self.run_command("'<,'>s/a/b/")
        self.assert_text("a\nb\nb\na")

    def test_errors(self):
        for command, message in [
            ( "5,2s/a/b/",     "" ),
            ( "3,99s/a/b/",    "aren't that many" ),
            ( "'<,'>s/a/b/",   "" ),
            ( "s/(/x/",        "valid regex" ),
            ( "s/a",           "" ),
            ( "s",             "" )
        ]:
            with self.subTest(command = command): self.assert_error(command, message)

        self.run_command("%s/zzz/a/")
        self.assert_says("Nothing to replace")



class AskingForEach(CommandModeCase):
    """ With the flag 'c'. """

    def setUp(self):
        super(AskingForEach, self).setUp()

        self.app.set_text("a a\na\na")
        self.run_command("%s/a/b/gc")

    def _is_marked(self) -> bool:
        buffer = self.app.buffer
        tag    = buffer.get_tag_table().lookup(buffer.search_highlight_key)

        return buffer.get_start_iter().has_tag(tag)


    def test_yes_and_no(self):
        self.assertTrue( self.prompt.startswith("1 of 4: Replace with 'b'?") )
        self.assertTrue( self._is_marked() )

        self.press("x")
        self.assertTrue( self.prompt.startswith("1 of 4"), "Other keys should do nothing" )
        self.assertEqual(self.line, "")

        self.press("y", "n", "y")
        self.assertTrue( self.prompt.startswith("4 of 4") )
        self.press("n")

        self.assertEqual(self.prompt, "")
        self.assertFalse( self._is_marked() )
        self.assert_one_undo("a a\na\na", "b a\nb\na")

    def test_all_others(self):
        self.press("n", "a")
        self.assert_text("a b\nb\nb")

    def test_quitting_keeps_what_was_replaced(self):
        self.press("y", "q")
        self.assert_text("b a\na\na")

    def test_escape_only_cancels(self):
        self.press("Escape")
        self.assert_text("a a\na\na")
        self.assert_says("Nothing was replaced")
        self.assertEqual(self.state, "COMMAND")

    def test_leaving_keeps_what_was_replaced(self):
        self.press("y")
        self.toggle()
        self.assertEqual(self.state, "INSERT")
        self.assertEqual(self.prompt, "")
        self.assert_text("b a\na\na")
