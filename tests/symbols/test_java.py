# Python imports

# Lib imports

# Application imports
from .case import SymbolsCase



BASE: str = '''package shop.base;

public abstract class Base<T> implements Named {
    protected int count, total = 0;
    public void save(String path,
                     boolean isNew) {}
    enum Kind { SMALL, BIG; Kind next() { return BIG; } }
}
'''
MAIN: str = '''package shop;

import java.util.List;
import shop.base.Base;
import other.lib.Window;

public class Main extends Base<String> {
    private final Base<Integer> view = null;
    private List<Base> many;
    private Window window;
    private Base[] all;
    static final int MAX = 3;

    public Main(Base given) {
        given.toString();
    }

    Base getBase(int a) { return view; }

    void start(Point point, Base... rest) {
        var made = new Base();
        for (Base item : many) {
            CODE
        }
    }

    record Point(int x, Base owner) {}
}

class Window2 {}
'''
FILES: dict[str, str] = {
    "src/shop/base/Base.java":  BASE,
    "src/shop/base/Named.java": "package shop.base;\ninterface Named { String getName(); int ID = 1; }\n",
    "src/shop/Main.java":       MAIN,
    "src/shop/Window.java":     "package shop;\nclass Window { void wrong() {} }\n"
}
BASE_NAMES: list[str] = ["count", "Kind", "save", "total", "getName", "ID"]
MAIN_NAMES: list[str] = ["all", "getBase", "many", "MAX", "Point", "start", "view", "window"]



class Java(SymbolsCase):
    def setUp(self):
        super(Java, self).setUp()
        self.open_project(FILES, "src/shop/Main.java")

    def assert_code(self, code: str, *names: str):
        self.assert_at( MAIN.replace("CODE", f"{code}^"), *names )


    def test_own_class_then_bases(self):
        self.assert_code("this.", *MAIN_NAMES, *BASE_NAMES)
        entries = { entry["text"]: entry for entry in self.get_entries() }
        self.assertEqual( entries["save"]["label"], "save(String path, boolean isNew)" )
        self.assertEqual( entries["getName"]["info"], "Named, src/shop/base/Named.java" )

        self.assert_code("super.", *BASE_NAMES)

    def test_types(self):
        for code, names in [
            ( "view.",                BASE_NAMES ),
            ( "this.view.",           BASE_NAMES ),
            ( "made.",                BASE_NAMES ),
            ( "item.",                BASE_NAMES ),
            ( "getBase().",           BASE_NAMES ),
            ( "this.getBase().",      BASE_NAMES ),
            ( "this.getBase.",        [] ),
            ( "point.",               ["owner", "x"] ),
            ( "point.owner().",       BASE_NAMES ),
            ( "Kind.",                ["BIG", "next", "SMALL"] ),
            ( "Kind.BIG.",            ["BIG", "next", "SMALL"] ),
            ( "foo(view.",            BASE_NAMES ),
            ( "many.",                [] ),
            ( "all.",                 [] ),
            ( "rest.",                [] ),
            # Note: The import tells that it's another one.
            ( "window.",              [] )
        ]:
            with self.subTest(code): self.assert_code(code, *names)

    def test_names(self):
        self.assert_code("MA", "many", "MAX", "Main")
        self.assert_code("sa", "save", "start")
        self.assert_code("Nam", "Named", "getName")
        self.assert_code("return")
