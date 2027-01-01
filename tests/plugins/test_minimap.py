# Python imports
import sys
import time

# Lib imports
from gi.repository import Gtk

# Application imports
from ..harness.cases import NewtonCase



FUNCTION: str = "def name_{0}(a):\n    \"\"\" é \"\"\"\n    if a:\n        return {0}\n\n"
# Note: So that Gtk takes a while for working out the heights of its lines.
BIG: str      = "".join( FUNCTION.format(i) for i in range(4000) )
SMALL: str    = "x = 1\n" * 20
# Note: In pixels.
TOLERANCE: int = 3
# Note: In seconds. It takes much less, but the computer could be busy.
SCROLL_TIME: float = 0.02



class Minimap(NewtonCase):
    plugins = ["code_minimap"]

    def setUp(self):
        super(Minimap, self).setUp()
        self.big = self.write("big.py", BIG)

    @property
    def map(self):
        plugin = self.app.get_plugin("code_minimap")
        return sys.modules[ type(plugin).__module__ ].code_minimap

    def open_big(self):
        self.app.open(self.big)
        self.wait_until_settled()

    def wait_until_settled(self):
        """ Until the heights of all lines are known, and the map is shown. """
        state = []

        def is_settled() -> bool:
            heights = (
                self.app.view.get_vadjustment().get_upper(),
                self.map.get_preferred_height().natural_height
            )
            if not state or not heights == state[0] or not self.map.get_child_visible():
                state[:] = [ heights, time.monotonic() ]

            return time.monotonic() - state[1] > 0.6

        self.app.wait_for(is_settled, "the map to settle", 40)

    def scroll(self, share: float):
        adjustment = self.app.view.get_vadjustment()
        adjustment.set_value( (adjustment.get_upper() - adjustment.get_page_size()) * share )

    def assert_in_sync(self, view = None):
        """ That the marked part starts at the first line that the view shows. """
        view   = view or self.app.view
        itr, _ = view.get_line_at_y( view.get_visible_rect().y )
        _, y   = self.map.buffer_to_window_coords(
            Gtk.TextWindowType.WIDGET, 0, self.map.get_line_yrange(itr).y
        )
        top, height = self.map.scrubber._get_place()

        self.assertIs( self.map.get_view(), view )
        self.assertAlmostEqual(top, y, delta = TOLERANCE)
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual( top + height, self.map.get_allocated_height() + TOLERANCE )


    def test_scrolling(self):
        self.open_big()
        for share in (0.03, 0.3, 0.77, 0.97, 1, 0):
            with self.subTest(share = share):
                self.scroll(share)
                # Note: Right away, as it'd be drawn at the wrong place otherwise.
                self.assert_in_sync()
                self.app.wait(50)
                self.assert_in_sync()

        self.scroll(0.5)
        self.app.wait(100)
        adjustment = self.app.view.get_vadjustment()
        start      = time.monotonic()
        for _ in range(100): adjustment.set_value( adjustment.get_value() + 51 )
        self.assertLess( (time.monotonic() - start) / 100, SCROLL_TIME )

    def test_hidden_while_lines_are_measured(self):
        self.app.open(self.big)
        self.app.wait_for(lambda: not self.map.get_child_visible(), "it to hide")
        self.wait_until_settled()
        self.assertTrue( self.map.get_child_visible() )

        hidden = []
        self.map.connect( "unmap", lambda widget: hidden.append(True) )
        for text in ("a\n", "a\n" * 30):
            self.app.buffer.insert( self.app.buffer.get_iter_at_line(5), text )
            self.app.wait(300)

        self.assertEqual( hidden, [], "Small edits shouldn't hide it" )

    def test_hidden_before_it_is_drawn(self):
        """ Or drawing it would go through every line. """
        self.open_big()
        buffer = self.app.buffer
        self.app.open( self.write("small.py", SMALL) )
        self.wait_until_settled()
        self.app.view.set_buffer(buffer)
        self.assertFalse( self.map.get_child_visible() )

    def test_edits_above(self):
        self.open_big()
        self.scroll(0.5)
        buffer = self.app.buffer
        buffer.insert( buffer.get_iter_at_line(5), "# new\n" * 3000 )
        self.wait_until_settled()
        self.assert_in_sync()
        buffer.delete( buffer.get_iter_at_line(5), buffer.get_iter_at_line(3005) )
        self.wait_until_settled()
        self.assert_in_sync()

    def test_switching_files(self):
        self.open_big()
        self.scroll(0.6)
        self.app.open( self.write("small.py", SMALL) )
        self.wait_until_settled()
        self.assert_in_sync()
        self.assertIs( self.map.get_buffer(), self.app.buffer )

        self.app.open(self.big)
        self.wait_until_settled()
        self.assert_in_sync()

    def test_zooming(self):
        self.open_big()
        self.scroll(0.4)
        for command in ("zoom_in", "zoom_out"):
            self.app.view.command.exec(command)
            self.app.wait(300)
            self.wait_until_settled()
            self.assert_in_sync()

    def test_split_panes(self):
        self.app.load_plugin("split_pane")
        self.addCleanup(self.app.unload_plugin, "split_pane")
        self.open_big()
        first  = self.app.view
        second = self.app.split_view()
        self.addCleanup(self.app.close_split, second)
        second.set_buffer(first.get_buffer())
        self.app.focus(second)
        self.wait_until_settled()
        self.scroll(0.4)
        self.app.wait(100)
        self.assert_in_sync(second)

        place = self.map.scrubber._get_place()
        first.get_vadjustment().set_value(0)
        self.app.wait(100)
        self.assertEqual( self.map.scrubber._get_place(), place, "It's about the other pane" )

        self.app.focus(first)
        self.wait_until_settled()
        self.assert_in_sync(first)

    def test_unloading(self):
        self.open_big()
        self.app.unload_plugin("code_minimap")
        self.scroll(0.2)
        self.app.load_plugin("code_minimap")
        self.app.focus(self.app.view)
        self.wait_until_settled()
        self.scroll(0.7)
        self.app.wait(100)
        self.assert_in_sync()
