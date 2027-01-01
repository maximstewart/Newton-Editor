# Python imports

# Lib imports

# Application imports
from .navigation_case import NavigationCase



class Python(NavigationCase):
    files = {
        "app/main.py": '''from app import pkg
count = 0 # @count


def raise_count():
    global count # @global
    count = 1 # @set

def outer():
    class Local:
        def method(self): ... # @method
        def other(self):
            self.method() # @usemethod


class Host(Mixin): # @host
    @property
    def parent(self): ... # @getter
    @parent.setter # @decorator
    def parent(self, value): ... # @setter
    def only_here(self): ... # @hostonly
    def start(self, view):
        self.view = None # @first
        self.view: Host = view # @second
        self.view # @useview
        pkg.inner # @submodule


class Mixin:
    def use(self):
        self.only_here() # @mixin


class Apart:
    def only_here(self): ... # @apart


def call(thing):
    thing.only_here() # @thing
    thing.Host # @thinghost
''',
        "app/pkg/__init__.py":     "",
        "app/pkg/inner.py":        "from ..limits import LIMIT # @limited\n",
        "app/limits.py":           "LIMIT = 1 # @limit\n",
        "app/pkg/limits.py":       "LIMIT = 2 # @wronglimit\n",
        "app/a/inner.py":          "",
        "app/opened.py":           "\n",
        "app/family.py":           '''class A:
    def run(self): ... # @a
class B(A):
    def run(self): ... # @b
class C(B):
    def run(self): ... # @c
def go(it):
    it.run() # @run
'''
    }

    def test_definitions(self):
        for mark, name, *expected in [
            ("setter",    "parent",    "getter"),
            ("mixin",     "only_here", "hostonly"),
            ("useview",   "view",      "first"),
            ("limited",   "LIMIT",     "limit"),
            ("set",       "count",     "count")
        ]:
            with self.subTest( (mark, name) ): self.assert_definition(mark, name, *expected)

    def test_submodules(self):
        found = []
        self.ask("definition", "submodule", "inner", lambda *result: found.append(result))
        self.app.wait_for(lambda: found, "the places")
        self.assertEqual(
            [ place.path for place in found[0][0] ], [ str(self.folder / "app/pkg/inner.py") ]
        )

    def test_references(self):
        for mark, name, *expected in [
            ("count",    "count",     "count", "global", "set"),
            ("method",   "method",    "method", "usemethod"),
            ("getter",   "parent",    "getter", "decorator", "setter"),
            ("hostonly", "only_here", "hostonly", "mixin?", "thing?"),
            ("apart",    "only_here", "apart", "thing?"),
            ("host",     "Host",      "host", "second")
        ]:
            with self.subTest( (mark, name) ): self.assert_references(mark, name, *expected)

    def test_implementations_are_listed_once(self):
        self.assert_implementations("run", "run", "b", "c")

    def test_new_uses_in_open_files(self):
        self.app.open(self.folder / "app/opened.py")
        self.app.set_text("from .limits import LIMIT # @opened\n")
        self.assert_references("limit", "LIMIT", "limit", "limited", "opened")



class Java(NavigationCase):
    files = {
        "Main.java": '''class Main extends Library {
    void run() { helper(); } // @use
}
class Other {
    void helper() {} // @helper
}
'''
    }

    def test_classes_based_on_libraries(self):
        """ They can have anything. """
        self.assert_references("helper", "helper", "helper", "use?")



class Godot(NavigationCase):
    files = {
        "main.gd": '''enum {
    SMALL, # not BIG
    BIG # @big
}
func run():
    print(BIG) # @use
'''
    }

    def test_comments(self):
        self.assert_definition("use", "BIG", "big")
