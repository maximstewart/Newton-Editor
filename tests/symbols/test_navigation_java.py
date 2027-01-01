# Python imports

# Lib imports

# Application imports
from .navigation_case import NavigationCase



MAIN: str = '''package shop;
import shop.base.Base; // @import
import java.util.List; // @library

public class Main extends Base { // @main
    private Base other; // @field
    private List<Base> all; // @all

    public Main(Base other) { // @constructor
        this.other = other; // @assign
    }

    @Override
    public void save(String path) { // @mainsave
        int count = 1; // @count
        other.save("x"); // @othersave
        save(path); // @own
        /* save */
        for (Base item : all) { // @loop
            item.close(); // @close
        }
        all.forEach(entry -> entry.save("")); // @lambda
        try { super.save(path); } catch (Exception error) { error.save(count); } // @super
        new Door().save(); // @door
        other // @multiline
            .save(""); // @chained
        Kind kind = Kind.BIG; // @kind
    }
}
'''



class Java(NavigationCase):
    files = {
        "src/shop/Main.java":       MAIN,
        "src/shop/Door.java":       '''package shop;
class Door { // @doorclass
    void save() {} // @doorsave
}
enum Kind { // @kinds
    SMALL, BIG // @big
}
''',
        "src/shop/base/Base.java":  '''package shop.base;
public class Base implements Named { // @base
    public void save(String path) {} // @basesave
    public void close() {} // @baseclose
}
''',
        "src/shop/base/Named.java": '''package shop.base;
interface Named { // @named
    void save(String path); // @namedsave
}
'''
    }

    def test_definitions(self):
        for mark, name, *expected in [
            ("import",    "Base",  "base"),
            ("main",      "Base",  "base"),
            ("constructor", "Main", "main"),
            ("othersave", "other", "field"),
            ("othersave", "save",  "basesave"),
            ("own",       "save",  "mainsave"),
            ("own",       "path",  "mainsave"),
            ("super",     "count", "count"),
            ("assign",    "other", "constructor"),
            ("close",     "item",  "loop"),
            ("close",     "close", "baseclose"),
            ("lambda",    "entry", "lambda"),
            ("door",      "Door",  "doorclass"),
            ("door",      "save",  "doorsave"),
            ("kind",      "BIG",   "big"),
            ("chained",   "save",  "mainsave", "basesave", "namedsave", "doorsave"),
            ("library",   "List")
        ]:
            with self.subTest( (mark, name) ): self.assert_definition(mark, name, *expected)

    def test_implementations(self):
        self.assert_implementations("named", "Named", "base", "main")
        self.assert_implementations("namedsave", "save", "basesave", "mainsave")
        self.assert_implementations("close", "close")

    def test_references(self):
        self.assert_references(
            "namedsave", "save", "namedsave", "basesave", "mainsave", "othersave", "own", "super",
            "lambda?", "super?", "chained?"
        )
        self.assert_references("doorsave", "save", "doorsave", "door", "lambda?", "super?", "chained?")
        self.assert_references("field", "other", "field", "assign", "othersave", "multiline")
        self.assert_references("constructor", "other", "constructor", "assign")
        self.assert_references("doorclass", "Door", "doorclass", "door")
