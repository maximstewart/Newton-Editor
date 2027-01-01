# Python imports

# Lib imports

# Application imports
from .case import SymbolsCase



BASE: str  = '''
LIMIT: int = 3


class Base:
    name: str = ""

    def __init__(self):
        super(Base, self).__init__()
        self.size = 1

    def save(self, path: str,
             is_new: bool = True) -> bool: ...

    def close(self): ...


def sort_all(items): ...
'''
OTHER: str = '''
from .base import Base


class Other(Base):
    def other(self): ...

    def get_base(self) -> Base: ...

    @property
    def parent(self) -> "Other": ...

    def close(self, now): ...
'''
HEAD: str  = '''
from gi.repository import Gtk
from .base import Base
from .other import Other as Renamed


class Main(Gtk.Window, Base):
    def __init__(self, given: Renamed = None):
        self.view: Renamed = None
        self.made          = Base()
        self.given         = given
        self.maybe: "Base | None" = None
        self.many: list[Base]     = []
        self.window        = Gtk.Window()
        self._hidden, self.pair = 1, 2

    def start(self, count, other: Renamed):
        made = Base()
'''
FILES: dict[str, str] = {
    "app/base.py":   BASE,
    "app/other.py":  OTHER,
    "app/main.py":   HEAD,
    "lib/window.py": "class Window:\n    def wrong(self): ...\n"
}
BASE_NAMES: list[str]  = ["close", "name", "save", "size", "__init__"]
OTHER_NAMES: list[str] = [
    "close", "get_base", "other", "parent", "name", "save", "size", "__init__"
]
MAIN_NAMES: list[str]  = [
    "given", "made", "many", "maybe", "pair", "start", "view", "window", "__init__", "_hidden",
    "close", "name", "save", "size"
]



class Members(SymbolsCase):
    def setUp(self):
        super(Members, self).setUp()
        self.open_project(FILES, "app/main.py")

    def test_own_class_then_bases(self):
        self.assert_at(f"{HEAD}        self.^\n", *MAIN_NAMES)
        entries = { entry["text"]: entry for entry in self.get_entries() }
        self.assertEqual(
            entries["save"],
            {
                "label": "save(path: str, is_new: bool = True)", "text": "save",
                "info":  "Base, app/base.py"
            }
        )
        self.assertEqual( entries["start"]["label"], "start(count, other: Renamed)" )
        self.assertEqual( entries["__init__"]["info"], "Main, app/main.py" )

    def test_while_typing(self):
        self.assert_at(f"{HEAD}        self.s^\n\n    def more(self): ...\n", "start", "save", "size", "close")
        self.assert_at(f"{HEAD}        if self.^\n\n    def more(self): ...\n", *sorted([*MAIN_NAMES[:8], "more"]), *MAIN_NAMES[8:])
        self.assert_at(f"{HEAD}        call(self.^\n", *MAIN_NAMES)
        self.assert_at(f"{HEAD}        self.zz^\n")
        # Note: Nothing is left to complete.
        self.assert_at(f"{HEAD}        self.start^\n")

    def test_base_class(self):
        for text in ["super().", "super(Main, self)."]:
            self.assert_at(f"{HEAD}        {text}^\n", *BASE_NAMES)

    def test_types(self):
        for text, names in [
            ( "self.view.",              OTHER_NAMES ),
            ( "self.given.",             OTHER_NAMES ),
            ( "other.",                  OTHER_NAMES ),
            ( "self.view.parent.",       OTHER_NAMES ),
            ( "self.view.get_base().",   BASE_NAMES ),
            ( "self.made.",              BASE_NAMES ),
            ( "self.maybe.",             BASE_NAMES ),
            ( "made.",                   BASE_NAMES ),
            ( "Base.",                   BASE_NAMES ),
            ( "Base().",                 BASE_NAMES ),
            ( "x = [made.",              BASE_NAMES ),
            # Note: It can't be told, or isn't the project's.
            ( "count.",                  [] ),
            ( "self.many.",              [] ),
            ( "self.window.",            [] ),
            ( "self.view.get_base.",     [] ),
            ( "self.view.nope.",         [] ),
            ( "Gtk.",                    [] ),
            ( "Gtk.Window.",             [] ),
            ( "call(1).",                [] ),
            ( "call(1).made.",           [] ),
            ( "items[0].",               [] ),
            ( "''.",                     [] ),
            ( "1.",                      [] )
        ]:
            with self.subTest(text):
                self.assert_at(f"{HEAD}        {text}^\n", *names)

    def test_later_values(self):
        self.assert_at(f"{HEAD}        made = count\n        made.^\n", *BASE_NAMES)
        self.assert_at(f"{HEAD}        made = Renamed()\n        made.^\n", *OTHER_NAMES)

    def test_attributes_of_others(self):
        self.assert_at("class A:\n    def f(self, b):\n        self.a = b.c = 1\n        self.^\n", "a", "f")

    def test_unsaved_base_class(self):
        """ That a class in another file is based on. """
        self.write("app/child.py", "from .main import Mine\nclass Child(Mine):\n    c = 1\n")
        self.write("app/main.py", "class Mine:\n    old = 1\n")
        for index in self.cache._indexes.values(): index._refreshed_at = None
        self.cache.prepare(self.app.file)
        self.wait_until_read()
        self.assert_at("class Mine:\n    new = 1\nChild.^\n", "c", "new")

    def test_outside_of_classes(self):
        self.assert_at(f"{HEAD}\nmade = Base()\nself.^\n")
        self.assert_at(f"{HEAD}\nmade = Base()\nmade.^\n", *BASE_NAMES)
        self.assert_at(f"{HEAD}\ndef f(a: Base):\n    def g():\n        a.^\n", *BASE_NAMES)

    def test_nested_classes(self):
        self.assert_at(
            "class A:\n    class B:\n        def b(self):\n            self.^\n    def a(self): ...\n", "b"
        )
        self.assert_at(
            "class A:\n    class B:\n        def b(self): ...\n    def a(self):\n        self.^\n",
            "a", "B"
        )
        self.assert_at(
            "class A:\n    class B:\n        def b(self): ...\n    def a(self):\n        self.B.^\n", "b"
        )

    def test_based_on_itself(self):
        self.assert_at("class A(B):\n    a = 1\n    def f(self): self.^\nclass B(A):\n    b = 1\n", "a", "f", "b")
        self.assert_at("class A(A):\n    def f(self):\n        self.^\n", "f")

    def test_definitions_in_blocks(self):
        self.assert_at(
            "try:\n    class A:\n        if x:\n            def f(self): ...\n        "
            "def g(self):\n            with x:\n                self.h = 1\n            self.^\n"
            "except E: ...\n",
            "f", "g", "h"
        )

    def test_letters_outside_of_ascii(self):
        self.assert_at("# é 😀\nclass A:\n    größe = 1\n    def f(self):\n        'é'; self.g^\n", "größe")



class Names(SymbolsCase):
    def setUp(self):
        super(Names, self).setUp()
        self.open_project({ **FILES, "app/more.py": "sortable = 1\nBases = 2\n" }, "app/main.py")

    def test_file_then_project(self):
        self.assert_at("def sorted_here(): ...\ndef nested():\n    sort_local = 1\nso^\n",
            "sorted_here", "sort_all", "sortable"
        )
        self.assertEqual( self.get_entries()[1]["info"], "app/base.py" )
        self.assertEqual( self.get_entries()[1]["label"], "sort_all(items)" )

    def test_how_many_letters(self):
        text = "def sorted_here(): ...\n"
        self.assert_at(f"{text}s^\n", "sorted_here")
        self.assert_at(f"{text}sl^\n")
        self.assert_at(f"{text}srl^\n", "sort_all", "sortable")

    def test_same_names(self):
        self.assert_at("class Base: ...\nBas^\n", "Base", "Bases")
        self.assertEqual( self.get_entries()[0]["info"], "app/main.py" )

    def test_nearest_class(self):
        """ Without an import it can only be guessed. """
        for folder in ["a", "app/deep", "z"]: self.write(f"{folder}/twin.py", f"class Twin:\n    {folder[-1]} = 1\n")
        self.app.wait(2100)
        self.cache.prepare(self.app.file)
        self.wait_until_read()
        self.assert_at("Twin.^\n", "p")

    def test_where_no_name_is_wanted(self):
        for text in [
            "^", "12^", "if_all = 1\nif^", "def so^", "class Ba^", "import so^", "from so^", "foo(1).so^",
            "x.so^", "'a'.so^"
        ]:
            with self.subTest(text): self.assert_at(f"{text}\n")

    def test_limit(self):
        self.write( "app/lots.py", "".join(f"lots_{i:03} = 1\n" for i in range(80)) )
        self.app.wait(2100)
        self.cache.prepare(self.app.file)
        self.wait_until_read()
        self.set_marked("lo^\n")
        names = self.get_names()
        self.assertEqual( (len(names), names[0], names[-1]), (50, "lots_000", "lots_049") )
