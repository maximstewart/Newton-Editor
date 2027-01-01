# Python imports

# Lib imports

# Application imports
from .navigation_case import NavigationCase



MAIN: str  = '''from .base import Base, LIMIT # @import
from .shapes import Shape as Form # @alias
from . import tools # @tools
from .pkg import Inner # @package
import os.path

first = 1 # @first


class Main(Base): # @main
    size = 2 # @size
    def __init__(self, given: Form, other): # @init
        self.view = given # @view
        self.view.draw() # @draw
        self.close() # @close
        other.close() # @unknown
        other.nothing()
        os.path.join("close") # @join
        tools.sort_all(LIMIT) # @sort
        # close
        "close LIMIT"

    def close(self): # @mainclose
        super().close() # @super
        for item in []: # @loop
            print(item) # @item
        item = [ first for first in "ab" ] # @again
        return first # @usefirst

    def own(self, item = first): # @own
        def inside(): ... # @nested
        inside() # @callnested
        Base(size = item) # @argument
        Inner().inner() # @inner
        return f"{item} first" # @format


def item(): ... # @function
item() # @callitem
'''
FILES: dict[str, str] = {
    "app/main.py":   MAIN,
    "app/base.py":   '''LIMIT = 1 # @limit
class Root: # @root
    def close(self): ... # @rootclose
class Base(Root): # @base
    size: int = 1 # @basesize
    def other(self): ...
''',
    "app/shapes.py": '''from .base import Base as Root # @rename
class Shape(Root): # @shape
    def draw(self): ... # @shapedraw
    def close(self): ... # @shapeclose
class Door: # @door
    def close(self): ... # @doorclose
    def shut(self):
        self.close() # @shut
''',
    "app/tools.py":  '''from .shapes import Door
def sort_all(items): # @sortall
    close = 1
    return close
def use(door: Door, shape: "Shape"):
    door.close() # @usedoor
    shape.close() # @useshape
''',
    "app/pkg/__init__.py": "from .inner import Inner # @reexport\n",
    "app/pkg/inner.py":    "class Inner: # @innerclass\n    def inner(self): ... # @innermethod\n",
    "lib/star.py":         "from app.base import *\nprint(LIMIT) # @star\n",
    "lib/same.py":         "LIMIT = 5 # @same\nprint(LIMIT) # @usesame\nprint(filter) # @builtin\n"
}



class Navigation(NavigationCase):
    files = FILES

    def test_definitions(self):
        for mark, name, *expected in [
            ("import",   "Base",     "base"),
            ("import",   "LIMIT",    "limit"),
            ("import",   "base",     "limit"),
            ("alias",    "Shape",    "shape"),
            ("alias",    "Form",     "shape"),
            ("init",     "Form",     "shape"),
            ("tools",    "tools",    "tools.py:1"),
            ("sort",     "tools",    "tools.py:1"),
            ("sort",     "sort_all", "sortall"),
            ("sort",     "LIMIT",    "limit"),
            ("package",  "Inner",    "innerclass"),
            ("package",  "pkg",      "reexport"),
            ("inner",    "inner",    "innermethod"),
            ("draw",     "view",     "view"),
            ("draw",     "draw",     "shapedraw"),
            ("close",    "close",    "mainclose"),
            ("super",    "close",    "rootclose"),
            ("view",     "given",    "init"),
            ("item",     "item",     "loop"),
            ("format",   "item",     "own"),
            ("own",      "first",    "first"),
            ("callnested", "inside", "nested"),
            ("callitem", "item",     "function"),
            ("argument", "size",     "basesize"),
            ("main",     "Main",     "main"),
            ("star",     "LIMIT",    "limit"),
            ("usesame",  "LIMIT",    "same"),
            # Note: The type isn't known, so it can be any.
            ("unknown",  "close",    "mainclose", "rootclose", "shapeclose", "doorclose"),
            # Note: Libraries and what Python has itself.
            ("join",     "join"),
            ("join",     "path"),
            ("builtin",  "filter"),
            ("item",     "print")
        ]:
            with self.subTest( (mark, name) ): self.assert_definition(mark, name, *expected)

    def test_implementations(self):
        for mark, name, *expected in [
            ("root",      "Root",  "base", "main", "shape"),
            ("rename",    "Base",  "main", "shape"),
            ("main",      "Main"),
            ("rootclose", "close", "mainclose", "shapeclose"),
            ("super",     "close", "mainclose", "shapeclose"),
            ("doorclose", "close"),
            ("view",      "given"),
            ("limit",     "LIMIT")
        ]:
            with self.subTest( (mark, name) ): self.assert_implementations(mark, name, *expected)

    def test_references(self):
        for mark, name, *expected in [
            ("doorclose", "close", "doorclose", "shut", "usedoor", "unknown?"),
            ("close",     "close",
                "mainclose", "close", "super", "rootclose", "unknown?"),
            ("base",      "Base",  "base", "import", "main", "argument", "rename", "rename", "shape"),
            ("shape",     "Shape", "shape", "alias", "alias", "init"),
            ("limit",     "LIMIT", "limit", "import", "sort", "star"),
            ("same",      "LIMIT", "same", "usesame"),
            ("first",     "first", "first", "own"),
            ("nested",    "inside", "nested", "callnested"),
            ("usefirst",  "first", "again", "again", "usefirst"),
            ("loop",      "item",  "loop", "item", "again"),
            ("own",       "item",  "own", "argument", "format"),
            ("function",  "item",  "function", "callitem"),
            ("basesize",  "size",  "basesize", "size", "argument"),
            ("tools",     "tools", "tools", "sort"),
            ("unknown",   "close",
                "mainclose?", "close?", "super?", "rootclose?", "unknown?", "useshape?",
                "shapeclose?", "doorclose?", "shut?", "usedoor?")
        ]:
            with self.subTest( (mark, name) ): self.assert_references(mark, name, *expected)

    def test_unsaved_changes(self):
        self.app.buffer.insert( self.app.buffer.get_start_iter(), "# é\n\n" )
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "'é'; Base().close() # @new\n" )
        self.assert_references(
            "rootclose", "close", "rootclose", "mainclose", "shapeclose", "close", "super", "new",
            "useshape", "unknown?"
        )
        self.assert_definition("new", "close", "rootclose")

    def test_places(self):
        found = []
        self.app.set_text("x = 'é'; größe = 1 # @a\n")
        self.ask("definition", "a", "größe", lambda *result: found.append(result))
        self.app.wait_for(lambda: found, "the places")
        place = found[0][0][0]
        self.assertEqual( (place.line, place.column, place.length), (0, 9, 5) )

    def test_broken_code(self):
        self.app.set_text("class A:\n    def f(self): ... # @f\n    def g(self):\n        self.f( # @use\n")
        self.assert_definition("use", "f", "f")
        self.assert_references("f", "f", "f", "use")

    def test_nothing_there(self):
        self.assert_nothing(7, 0)
        # Note: In a comment.
        self.assert_nothing(19, 12)

    def assert_nothing(self, line: int, column: int):
        found = []
        self.ask_at( "definition", line, column, lambda *result: found.append(result) )
        self.app.wait_for(lambda: found, "the answer")
        self.assertEqual( found, [ ([], "") ] )

    def test_only_the_last_one_answers(self):
        found = []
        self.ask( "references", "close", "close", lambda *result: found.append("first") )
        self.ask( "references", "first", "first", lambda *result: found.append("second") )
        self.app.wait(500)
        self.assertEqual(found, ["second"])

    def test_unloading(self):
        found = []
        self.ask( "references", "close", "close", lambda *result: found.append(result) )
        self.app.unload_plugin("symbols_completer")
        self.app.wait(300)
        self.assertEqual( found, [ ([], "The symbols completer was unloaded") ] )
