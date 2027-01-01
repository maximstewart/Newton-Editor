# Python imports

# Lib imports

# Application imports
from ..harness.requirements import DEBUGPY
from .case import DebuggerCase



SOURCE: str = """
def add(items):
    total = 0
    for item in items:
        total += item
    return total

add([1, 2, 3])
"""
ADDING: str = "total += item"

LOOP: str = """
for n in range(5):
    double = n * 2
    print("r", double)
print("end")
"""



class Values(DebuggerCase):
    requires = [DEBUGPY]

    def setUp(self):
        super(Values, self).setUp()

        self.open("main.py", SOURCE)
        self.toggle(ADDING)
        self.start(ADDING)

    def test_evaluating(self):
        self.assertEqual( self.evaluate("len(items) * 10"), "30" )
        self.assertIn( "NameError: name 'nope'", self.evaluate("nope") )
        self.assertEqual( self.evaluate("total = 100"), "Done" )
        self.assertEqual( self.get_value("total"), "100" )
        self.assertIn( "total = 100", self.get_inline_values()[ self.find_line(ADDING) ] )

    def test_watching(self):
        for text in ["total + 1", "items", "nope"]: self.watch(text)
        self.assertEqual( self.get_value("total + 1"), "1" )
        self.assertIn( "NameError", self.get_value("nope") )
        watches = self.saved["projects"][ str(self.folder) ]["watches"]
        self.assertEqual( watches, ["total + 1", "items", "nope"] )

        self.resume(ADDING)
        self.assertEqual( self.get_value("total + 1"), "2" )
        self.select_frame(1)
        self.assertIn( "NameError", self.get_value("total + 1") )

    def test_changing(self):
        self.set_value("total", "7")
        self.assertEqual( self.get_value("total"), "7" )
        self.resume(ADDING)
        self.assertEqual( self.get_value("total"), "8" )



class Conditions(DebuggerCase):
    requires = [DEBUGPY]

    def setUp(self):
        super(Conditions, self).setUp()

        self.open("loop.py", LOOP)
        self.toggle("print(\"r\"")

    def test_condition(self):
        self.change(3, condition = "n == 3")
        self.start(3)
        self.assertEqual( self.get_value("double"), "6" )
        self.finish()

    def test_hit_count(self):
        self.change(3, hit_condition = "2")
        self.start(3)
        self.assertEqual( self.get_value("n"), "1" )

    def test_log(self):
        self.change(3, log_message = "got {double}")
        self.act("start")
        self.wait_until_ended()
        self.assertIn( "got 8", self.get_console() )

    def test_disabled(self):
        self.change(3, is_enabled = False)
        self.toggle("end")
        self.start("end")
