# Python imports

# Lib imports

# Application imports
from .case import SyntaxCase



# Note: Some code for each, and what has to be found in it, in this order.
LANGUAGES: dict[str, tuple[str, str]] = {
    "a.py": (
        "# hi\n@wraps(x)\nclass Foo(Base):\n    def run(self, a: int, *args):\n"
        "        return f\"é {len(a) + 1}\\n\" if not None else MAX\n",
        "# hi:comment @wraps:function class:keyword Foo:type Base:type def:keyword run:function "
        "self:variable.builtin a:variable.parameter int:type *:operator args:variable.parameter "
        "return:keyword f\"é :string len:function.builtin +:operator 1:number \\n:escape \":string "
        "if:keyword not:keyword None:constant.builtin else:keyword MAX:constant"
    ),
    "a.js": (
        "// c\nconst f = (x) => `a ${x.y(1)}`;\nthis.z = /re/g;\nconst e = <div id=\"x\">hi</div>;\n",
        "// c:comment const:keyword f:function =:operator x:variable.parameter =>:operator "
        "`a :string y:function 1:number `:string this:variable.builtin =:operator /re/g:string.special "
        "const:keyword =:operator div:tag id:attribute =:operator \"x\":string div:tag"
    ),
    "a.html": (
        "<!-- c --><p class=\"x\">a &amp; b</p>\n<style>p { color: red; }</style>\n"
        "<script>let a = \"b\"; /* c\nd */</script>\n",
        "<!-- c -->:comment p:tag class:attribute \"x\":string &amp;:escape p:tag style:tag p:tag "
        "color:property style:tag script:tag let:keyword =:operator \"b\":string "
        "/* c\nd */:comment script:tag"
    ),
    "a.css": (
        "/* c */\n@media (max-width: 10px) { a.b:hover { --x: #fff; color: url(\"x\") !important; } }\n",
        "/* c */:comment @media:keyword max-width:property 10:number px:type.builtin a:tag "
        "b:attribute hover:function.builtin --x:variable.parameter #fff:number color:property "
        "url:function \"x\":string !important:keyword"
    ),
    "a.json": (
        "{\"a\": [1, \"b\\n\", true]}\n",
        "\"a\":key 1:number \"b:string \\n:escape \":string true:constant.builtin"
    ),
    "A.java": (
        "/** c */\n@Foo(\"x\")\npublic class A extends B {\n    int f(String a) "
        "{ return this.g(a) + MAX; }\n}\n",
        "/** c */:comment @Foo:function \"x\":string public:keyword class:keyword A:type "
        "extends:keyword B:type int:type.builtin f:function String:type a:variable.parameter "
        "return:keyword this:variable.builtin g:function +:operator MAX:constant"
    ),
    "a.c": (
        "#include <a.h>\n#define MAX 3\nstatic int f(char *s) { return g(s, 'c') || NULL; } /* c */\n",
        "#include:keyword <a.h>:string #define:keyword MAX:constant static:keyword int:type.builtin "
        "f:function char:type.builtin *:operator s:variable.parameter return:keyword g:function "
        "'c':string ||:operator NULL:constant.builtin /* c */:comment"
    ),
    "a.cpp": (
        "class A : public B { ~A(); void f(int &z) override; };\n"
        "int main() { return std::max<int>(nullptr, \"a\"); } // c\n",
        "class:keyword A:type public:keyword B:type ~A:function void:type.builtin f:function "
        "int:type.builtin &:operator z:variable.parameter override:keyword int:type.builtin "
        "main:function return:keyword std:type :::operator max:function int:type.builtin "
        "nullptr:constant.builtin \"a\":string // c:comment"
    ),
    "a.go": (
        "package main // c\nfunc (a *A) Run(x string) error { y := len(x); return b.C(\"a\", 1.5, nil) }\n",
        "package:keyword // c:comment func:keyword a:variable.parameter *:operator A:type "
        "Run:function x:variable.parameter string:type.builtin error:type.builtin :=:operator "
        "len:function.builtin return:keyword C:function \"a\":string 1.5:number nil:constant.builtin"
    ),
    "a.sh": (
        "#!/bin/bash\nA=\"b ${C}\"\nif grep -q 'x' $1; then\n    echo 1 | cat\nfi\nfoo() { local d; }\n",
        "#!/bin/bash:comment A:key =:operator \"b :string ${C}:key \":string if:keyword "
        "grep:function -q:variable.parameter 'x':string $1:key then:keyword echo:function.builtin "
        "1:number |:operator cat:function fi:keyword foo:function local:keyword d:key"
    ),
    "a.md": (
        "# Title\n\nSome *em*, **strong**, `code`, [a](http://b.c).\n\n> - x *y\n> z* w\n\n"
        "```py\ndef a(): return \"x\"\n```\n\n```nope\nif\n```\n\n<b>x</b>\n",
        "# Title\n:heading *em*:emphasis **strong**:strong `code`:raw a:string http://b.c:link "
        "> - :keyword *y\n:emphasis > :keyword z*:emphasis ```:comment py:type def:keyword "
        "a:function return:keyword \"x\":string ```:comment ```:comment nope:type if\n:raw "
        "```:comment <b>:tag </b>:tag"
    ),
    "a.xml": (
        "<?xml version=\"1.0\"?>\n<!-- c -->\n<a b=\"c\">t &amp;<d/></a>\n",
        "xml:keyword version:attribute 1.0:number <!-- c -->:comment a:tag b:attribute "
        "\"c\":string &amp;:escape d:tag a:tag"
    ),
    "a.yaml": (
        "# c\na: 1\n\"b\": [x, 'y', true]\nc: &an !tag z\n",
        "# c:comment a:key 1:number \"b\":key x:string 'y':string true:constant.builtin c:key "
        "an:variable.builtin !tag:type z:string"
    ),
    "a.toml": (
        "# c\n[a.b]\nx = \"a\\n\"\ny.z = [1, true]\n",
        "# c:comment a.b:type x:key \"a:string \\n:escape \":string y:key z:key 1:number "
        "true:constant.builtin"
    )
}



class Languages(SyntaxCase):
    def assert_styles(self, expected: str):
        """ Each part has to be there, in the same order. Others can be in between. """
        found = [ f"{text}:{style}" for text, style in self.get_parts() ]
        self.assertEqual( " ".join(found).split(" "), expected.split(" ") )


    def test_styles(self):
        for name, (text, expected) in LANGUAGES.items():
            with self.subTest(name = name):
                self.open_code(name, text)
                self.assert_styles(expected)
                self.assertEqual(self.scheme_id, "syntax-theme-one-dark-plain")

    def test_all_queries_load(self):
        """ They wouldn't if the grammars were built from other versions. """
        grammars = self.plugin.painter._grammars
        from syntax_theme.syntax.grammars import NAMES, QUERIES_PATH

        styles = set( self.plugin.themes.picked.styles )
        names  = [ path.name for path in QUERIES_PATH.iterdir() if path.is_dir() ]
        self.assertEqual( set(NAMES) - set(names), set() )
        for name in names:
            query = grammars.find(name).styles
            used  = { query.capture_name(index) for index in range(query.capture_count) }
            self.assertEqual( used - styles - {"none"}, set(), name )

    def test_others_use_gtksource(self):
        """ With the theme's colors, and comments have to be known to completers. """
        for name, text in [ ("a.gd", "# hi\n"), ("a.py", "# hi\n") ]:
            self.open_code(name, text)
            self.app.buffer.ensure_highlight(*self.app.buffer.get_bounds())
            itr = self.app.buffer.get_iter_at_offset(3)
            self.assertTrue( self.app.buffer.iter_has_context_class(itr, "comment"), name )

        self.app.open( self.folder / "a.gd" )
        self.assertEqual(self.scheme_id, "syntax-theme-one-dark")
        self.assertEqual( self.get_parts(), [] )
        scheme = self.app.buffer.get_style_scheme()
        self.assertEqual(scheme.get_style("def:comment").props.foreground, "#5c6370")
        self.assertIsNone( scheme.get_style("text").props.background )

    def test_setting_the_type(self):
        view = self.app.view
        self.app.set_text("a = 1 # b\n")
        for language, style in [ ("python", ("# b", "comment")), ("json", ("1", "number")) ]:
            view.command.exec_with_args("set_file_type", view, language)
            self.wait_until_colored()
            self.assertIn( style, self.get_parts() )

        view.command.exec_with_args("set_file_type", view, "ini")
        self.assertEqual( self.get_parts(), [] )
        self.assertEqual(self.scheme_id, "syntax-theme-one-dark")
