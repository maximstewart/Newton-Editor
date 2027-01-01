# Python imports
import keyword
import re

from dataclasses import dataclass
from functools import lru_cache

# Lib imports

# Application imports
from ..dto import ClassInfo, NameUse, Scope, Symbol, CLASS, FUNCTION, PROPERTY, VARIABLE
from .tree_reader import TreeReader



# Note: What can have definitions in it.
BLOCKS: frozenset[str]     = frozenset([
    "module", "block", "ERROR", "expression_statement", "if_statement", "elif_clause",
    "else_clause", "try_statement", "except_clause", "finally_clause", "with_statement",
    "for_statement", "while_statement", "match_statement", "case_clause"
])
# Note: What's between a name and where several get their values at once.
PATTERNS: frozenset[str]   = frozenset([
    "pattern_list", "tuple_pattern", "list_pattern", "list_splat_pattern",
    "dictionary_splat_pattern", "as_pattern_target"
])
# Note: What gives a name its value, and which part of it the name is.
BINDINGS: dict[str, str]   = {
    "assignment": "left", "augmented_assignment": "left", "for_statement": "left",
    "for_in_clause": "left", "named_expression": "name", "default_parameter": "name",
    "typed_default_parameter": "name"
}
PROPERTIES: tuple[str, ...] = ("property", "cached_property", "functools.cached_property")



@dataclass
class Place:
    """ What the code that's being read is in. """
    owner: ClassInfo = None
    scope: Scope     = None
    # Note: What a method calls its object.
    self_name: str   = ""



class PythonReader(TreeReader):
    extension: str                = ".py"
    language: str                 = "python"
    naming_words: tuple[str, ...] = ("def", "class", "import", "from", "as")
    keywords: frozenset[str]      = frozenset(keyword.kwlist)
    self_names: tuple[str, ...]   = ("self", "cls")
    super_names: tuple[str, ...]  = ("super()",)
    needs_imports: bool           = True

    def _read_tree(self, root):
        self._read_block( root, Place() )

    def _read_block(self, node, place: Place):
        for child in node.named_children:
            match child.type:
                case "class_definition":
                    self._read_class(child, place)
                case "function_definition":
                    self._read_function(child, place, False)
                case "decorated_definition":
                    self._read_decorated(child, place)
                case "assignment":
                    self._read_assignment(child, place)
                case "import_from_statement" | "import_statement":
                    self._read_import(child)
                case kind if kind in BLOCKS:
                    self._read_block(child, place)

    def _read_decorated(self, node, place: Place):
        definition = node.child_by_field_name("definition")
        if not definition: return

        if definition.type == "class_definition":
            self._read_class(definition, place)
            return

        names = [
            self._get_text(child).lstrip("@ ").strip()
            for child in node.named_children if child.type == "decorator"
        ]
        # Note: Setters have the same name, so the property comes first anyway.
        self._read_function(
            definition, place, any( name in PROPERTIES for name in names )
        )

    def _read_class(self, node, place: Place):
        name  = self._get_field(node, "name")
        bases = node.child_by_field_name("superclasses")
        info  = ClassInfo(
            name  = name,
            bases = [
                get_type( self._get_text(child) ) for child in bases.named_children
                if child.type in ("identifier", "attribute", "subscript")
            ] if bases else [],
            start = node.start_point[0],
            end   = node.end_point[0],
            path  = self._file.path
        )
        info.line, info.column = self._get_position( node.child_by_field_name("name") )
        self._file.classes.append(info)
        self._add( Symbol(name, CLASS, name, name, info.line, info.column), place )

        body = node.child_by_field_name("body")
        if body: self._read_block( body, Place(info) )

    def _read_function(self, node, place: Place, is_property: bool):
        name       = self._get_field(node, "name")
        parameters = node.child_by_field_name("parameters")
        types      = dict(place.scope.types) if place.scope else {}
        inner      = Scope( node.start_point[0], node.end_point[0], types )
        names      = self._read_parameters(parameters, inner) if parameters else []
        is_method  = bool(place.owner) and not place.scope
        self_name  = names[0] if is_method and names else ""

        line, column = self._get_position( node.child_by_field_name("name") )
        text         = self._get_text(parameters)
        if self_name in self.self_names:
            text = re.sub(rf"^\(\s*{self_name}\s*,?\s*", "(", text)

        self._file.scopes.append(inner)
        self._add( Symbol(
            name   = name,
            kind   = PROPERTY if is_property else FUNCTION,
            label  = name if is_property else self._get_label(name, text),
            type   = get_type( self._get_field(node, "return_type") ),
            line   = line,
            column = column
        ), place )

        body = node.child_by_field_name("body")
        if body: self._read_block( body, Place(place.owner, inner, self_name) )

    def _read_parameters(self, node, scope: Scope) -> list[str]:
        names = []
        for child in node.named_children:
            name = self._get_field(child, "name")
            if not name and child.type == "typed_parameter":
                name = self._get_text( child.named_children[0] )
            elif not name:
                name = self._get_text(child)

            names.append(name)
            scope.types[name] = get_type( self._get_field(child, "type") )

        return names

    def _read_assignment(self, node, place: Place):
        left  = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        kind  = get_type( self._get_field(node, "type") ) or self._get_value_type(right, place.scope)
        names = [left]
        if left.type in ("pattern_list", "tuple_pattern", "list_pattern"):
            names = left.named_children
            kind  = ""

        for item in names:
            text = self._get_text(item)
            if item.type == "identifier":
                if place.scope:
                    # Note: The last one counts, but not if it tells less.
                    place.scope.types[text] = kind or place.scope.types.get(text, "")
                elif not text.startswith("__"):
                    self._add( Symbol(text, VARIABLE, text, kind, *self._get_position(item)), place )
            elif item.type == "attribute" and place.owner and place.self_name \
                and self._get_field(item, "object") == place.self_name:
                part = item.child_by_field_name("attribute")
                name = self._get_text(part)
                place.owner.add( Symbol(name, VARIABLE, name, kind, *self._get_position(part)) )

        if right and right.type == "assignment":
            self._read_assignment(right, place)

    def _get_value_type(self, node, scope: Scope) -> str:
        if not node: return ""
        if node.type == "call": return get_type( self._get_field(node, "function") )
        if node.type == "identifier" and scope: return scope.types.get( self._get_text(node), "" )

        return ""

    def _read_import(self, node):
        module = self._get_field(node, "module_name")
        if any( child.type == "wildcard_import" for child in node.named_children ):
            self._file.wildcards.append(module)

        for child in node.children_by_field_name("name"):
            name  = self._get_field(child, "name") or self._get_text(child)
            alias = self._get_field(child, "alias")

            if module:
                self._file.imports[alias or name] = (module, name)
            elif alias:
                self._file.imports[alias] = (name, "")
            else:
                # Note: 'import a.b' only makes the name 'a'.
                first                     = name.split(".")[0]
                self._file.imports[first] = (first, "")

    def _describe(self, use: NameUse, node):
        parent = node.parent
        if parent.type == "keyword_argument":
            if not parent.child_by_field_name("name") == node: return

            call       = parent.parent.parent
            use.callee = self._get_field(call, "function") or "?"
            return

        use.is_global = parent.type in ("global_statement", "nonlocal_statement")
        use.is_naming = parent.type in ("function_definition", "class_definition") \
            and parent.child_by_field_name("name") == node
        use.is_bound  = use.is_naming or self._is_bound(node)

    def _is_bound(self, node) -> bool:
        parent = node.parent
        while parent.type in PATTERNS:
            if parent.type == "as_pattern_target": return True
            node, parent = parent, parent.parent

        if parent.type in ("parameters", "lambda_parameters"): return True
        if parent.type == "typed_parameter": return parent.named_children[0] == node

        part = BINDINGS.get(parent.type)
        return bool(part) and parent.child_by_field_name(part) == node

    def _add(self, symbol: Symbol, place: Place):
        """ What's defined in a function can't be used elsewhere. """
        if place.scope or not symbol.name: return
        ( place.owner or self._file ).add(symbol)



@lru_cache(maxsize = 4096)
def get_type(text: str) -> str:
    """ Returns an empty text if it isn't a single class. """
    if not text: return ""

    text  = text.strip().strip("\"'").strip()
    names = [ name.strip() for name in text.split("|") if not name.strip() == "None" ]
    if not len(names) == 1: return ""

    optional = re.fullmatch(r"(?:\w+\.)*Optional\[(.+)\]", names[0], re.DOTALL)
    if optional: return get_type(optional[1])

    # Note: Classes can have types too, such as 'Singleton[int]', but lists aren't what's in them.
    name = re.fullmatch(r"([\w.]+)(?:\[.*\])?", names[0], re.DOTALL)
    return name[1] if name else ""
