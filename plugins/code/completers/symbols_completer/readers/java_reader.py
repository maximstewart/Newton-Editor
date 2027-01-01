# Python imports
import re

# Lib imports

# Application imports
from ..dto import ClassInfo, Scope, Symbol, CLASS, FUNCTION, VARIABLE
from .tree_reader import TreeReader



CLASSES: frozenset[str] = frozenset([
    "class_declaration", "interface_declaration", "enum_declaration", "record_declaration"
])



class JavaReader(TreeReader):
    extension: str                = ".java"
    language: str                 = "java"
    naming_words: tuple[str, ...] = ("class", "interface", "enum", "record", "import", "package")
    keywords: frozenset[str]      = frozenset(
        "abstract assert boolean break byte case catch char class const continue default do "
        "double else enum extends false final finally float for if implements import instanceof "
        "int interface long native new null package private protected public record return short "
        "static super switch synchronized this throw throws transient true try var void volatile "
        "while yield".split()
    )
    self_names: tuple[str, ...]   = ("this",)
    super_names: tuple[str, ...]  = ("super",)
    has_implicit_self: bool       = True

    def _read_tree(self, root):
        for child in root.named_children:
            if child.type == "import_declaration":
                self._read_import(child)
            elif child.type in CLASSES:
                self._read_class(child, None)
            elif child.type == "ERROR":
                self._read_tree(child)

    def _read_import(self, node):
        path = next( (child for child in node.named_children if child.type == "scoped_identifier"), None )
        if not path or any( child.type == "asterisk" for child in node.named_children ): return

        name                     = self._get_field(path, "name")
        self._file.imports[name] = (self._get_text(path), name)

    def _read_class(self, node, owner: ClassInfo):
        name = self._get_field(node, "name")
        info = ClassInfo(
            name  = name,
            bases = self._get_bases(node),
            start = node.start_point[0],
            end   = node.end_point[0],
            path  = self._file.path
        )
        self._file.classes.append(info)
        ( owner or self._file ).add( Symbol(name, CLASS, name, name) )

        if node.type == "record_declaration":
            for parameter in self._get_parameters(node):
                part = self._get_field(parameter, "name")
                info.add( Symbol(
                    part, FUNCTION, f"{part}()", get_type( self._get_field(parameter, "type") )
                ) )

        body = node.child_by_field_name("body")
        if body: self._read_body(body, info)

    def _get_bases(self, node) -> list[str]:
        bases = []
        for child in node.named_children:
            if not child.type in ("superclass", "super_interfaces", "extends_interfaces"): continue

            for item in child.named_children:
                types  = item.named_children if item.type == "type_list" else [item]
                bases += [ get_type( self._get_text(kind) ) for kind in types ]

        return bases

    def _read_body(self, node, owner: ClassInfo):
        for child in node.named_children:
            match child.type:
                case "field_declaration" | "constant_declaration":
                    self._read_variables(child, owner.add)
                case "method_declaration" | "constructor_declaration":
                    self._read_method(child, owner)
                case "enum_constant":
                    name = self._get_field(child, "name")
                    owner.add( Symbol(name, VARIABLE, name, owner.name) )
                case "enum_body_declarations" | "ERROR":
                    self._read_body(child, owner)
                case kind if kind in CLASSES:
                    self._read_class(child, owner)

    def _read_method(self, node, owner: ClassInfo):
        scope = Scope( node.start_point[0], node.end_point[0] )
        self._file.scopes.append(scope)

        for parameter in self._get_parameters(node):
            name              = self._get_field(parameter, "name")
            scope.types[name] = get_type( self._get_field(parameter, "type") )

        # Note: Constructors are only used through the name of the class.
        if node.type == "method_declaration":
            name = self._get_field(node, "name")
            owner.add( Symbol(
                name  = name,
                kind  = FUNCTION,
                label = self._get_label( name, self._get_field(node, "parameters") ),
                type  = get_type( self._get_field(node, "type") )
            ) )

        body = node.child_by_field_name("body")
        if body: self._read_statements(body, owner, scope)

    def _get_parameters(self, node) -> list:
        parameters = node.child_by_field_name("parameters")
        if not parameters: return []

        # Note: There are also spread parameters, which are arrays.
        return [ child for child in parameters.named_children if child.type == "formal_parameter" ]

    def _read_statements(self, node, owner: ClassInfo, scope: Scope):
        def add(symbol: Symbol):
            scope.types[symbol.name] = symbol.type

        for child in node.named_children:
            if child.type == "local_variable_declaration":
                self._read_variables(child, add)
            elif child.type == "enhanced_for_statement":
                name              = self._get_field(child, "name")
                scope.types[name] = get_type( self._get_field(child, "type") )
            elif child.type in CLASSES:
                self._read_class(child, owner)
                continue

            self._read_statements(child, owner, scope)

    def _read_variables(self, node, add: callable):
        kind = get_type( self._get_field(node, "type") )

        for child in node.children_by_field_name("declarator"):
            name  = self._get_field(child, "name")
            value = child.child_by_field_name("value")
            own   = kind
            if kind == "var":
                is_new = value and value.type == "object_creation_expression"
                own    = get_type( self._get_field(value, "type") ) if is_new else ""

            add( Symbol(name, VARIABLE, name, own) )



def get_type(text: str) -> str:
    """ Returns an empty text for arrays. """
    name = re.fullmatch(r"([\w.]+)\s*(?:<.*>)?", text.strip(), re.DOTALL)
    return name[1] if name else ""
