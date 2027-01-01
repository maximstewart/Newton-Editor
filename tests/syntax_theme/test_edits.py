# Python imports
import random

# Lib imports

# Application imports
from .case import SyntaxCase
from .test_languages import LANGUAGES



PIECES: list[str] = [
    "\"", "'", "`", "/*", "*/", "\n", "#", "(", ")", "{", "}", "<", ">", "é", "😀 ", "if ", "x", " ",
    "\"\"\"", "//", "</script>", "```", "-", "    ", "\r\n", "$", "[a]"
]



class Edits(SyntaxCase):
    def assert_as_new(self, what: str = ""):
        """ The colors have to be those that the same text gets when it's opened. """
        self.wait_until_colored()
        parts       = self.get_parts()
        highlighter = self.get_highlighter(self.app.buffer)
        text        = self.app.text

        highlighter._start()
        self.wait_until_colored()
        self.assertEqual( parts, self.get_parts(), f"{what}: {text!r}" )

    def test_random_edits(self):
        source = random.Random(5)
        for name, (text, _) in LANGUAGES.items():
            self.open_code(name, text * 3)
            buffer = self.app.buffer
            for count in range(40):
                place = source.randint( 0, buffer.get_char_count() )
                itr   = buffer.get_iter_at_offset(place)
                if source.random() < 0.3:
                    buffer.delete( itr, buffer.get_iter_at_offset( place + source.randint(1, 15) ) )
                else:
                    buffer.insert( itr, source.choice(PIECES) )

                # Note: Some are seen together, as when pasting or changing many lines.
                if source.random() < 0.3: continue
                self.assert_as_new(f"{name}, edit {count}")

    def test_code_in_other_languages(self):
        self.open_code( "a.html", "<p>\n<script>\na = 12;\nb = 3;\nc = 4; /**/\n</script>\n" )
        buffer = self.app.buffer
        # Note: This has the same length, and the next changes lines further down.
        for old, new in [ ("12", "if"), ("a = ", "/* a "), ("/*", "//"), ("3", "'é'"), ("é", "è") ]:
            start = self.app.text.index(old)
            buffer.delete( *[ buffer.get_iter_at_offset(start + size) for size in [0, len(old)] ] )
            buffer.insert( buffer.get_iter_at_offset(start), new )
            self.assert_as_new(new)

    def test_while_coloring(self):
        """ What's still to be colored moves along. """
        self.open_code("a.py", "x = 1 # é\n" * 3000)
        highlighter = self.get_highlighter(self.app.buffer)
        for line in [0, 1500]:
            highlighter._start()
            highlighter._update()
            self.app.buffer.insert( self.app.buffer.get_iter_at_line(line), "y = 2\n" * 1000 )
            self.wait_until_colored()
            self.assertEqual( len( self.get_parts() ), 9000 + (2000 if line == 0 else 4000) )

    def test_undo_and_replacing(self):
        self.open_code("a.py", "x = 1\n")
        before = self.get_parts()

        self.app.buffer.begin_user_action()
        self.app.buffer.delete( *self.app.buffer.get_bounds() )
        self.app.buffer.insert( self.app.buffer.get_start_iter(), "def f(): ...\n" )
        self.app.buffer.end_user_action()
        self.wait_until_colored()
        self.assertIn( ("def", "keyword"), self.get_parts() )

        self.undo()
        self.assert_text("x = 1\n")
        self.wait_until_colored()
        self.assertEqual( self.get_parts(), before )

        self.app.set_text("")
        self.assert_as_new()

    def test_not_an_edit(self):
        """ Coloring must not count as a change. """
        self.open_code("a.py", "x = 1\n")
        self.assertFalse( self.app.buffer.get_modified() )
        self.assertFalse( self.app.buffer.can_undo() )

    def test_visible_lines_first(self):
        self.open_code("a.py", "x = 1 # a\n" * 20_000)
        highlighter = self.get_highlighter(self.app.buffer)
        self.assertEqual( len( self.get_parts() ), 60_000 )

        highlighter._start()
        highlighter._update()
        self.assertTrue(highlighter._pending)
        self.assertEqual( self.get_names( self.app.buffer.get_start_iter().copy() ), [] )
        self.assertEqual( self.get_names( self.app.buffer.get_iter_at_offset(4) ), ["number"] )
        self.assertEqual( self.get_names( self.app.buffer.get_iter_at_line_offset(19_000, 4) ), [] )

        vadjustment = self.app.view.get_vadjustment()
        vadjustment.set_value(vadjustment.get_upper() / 2)
        highlighter._update()
        line = self.app.view.get_line_at_y( self.app.view.get_visible_rect().y )[0].get_line()
        self.assertGreater(line, 1000)
        self.assertEqual( self.get_names( self.app.buffer.get_iter_at_line_offset(line, 4) ), ["number"] )

    def test_large_files(self):
        """ They're left to GtkSource, and it's noticed if one gets large or small. """
        from syntax_theme import highlighter

        size, highlighter.MAX_SIZE = highlighter.MAX_SIZE, 20
        try:
            self.open_code("a.py", "x = 1\n")
            self.assertEqual(self.scheme_id, "syntax-theme-one-dark-plain")
            self.app.set_text("x = 1\n" * 10)
            self.assertEqual( (self.scheme_id, self.get_parts()), ("syntax-theme-one-dark", []) )
            self.app.set_text("x = 1\n")
            self.wait_until_colored()
            self.assertEqual( self.get_parts(), [ ("=", "operator"), ("1", "number") ] )
        finally:
            highlighter.MAX_SIZE = size
