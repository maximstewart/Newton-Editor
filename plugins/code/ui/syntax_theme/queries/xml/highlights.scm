; XML declaration
"xml" @keyword

[
  "version"
  "encoding"
  "standalone"
] @attribute

(EncName) @string

(VersionNum) @number

[
  "yes"
  "no"
] @constant.builtin

; Processing instructions
(PI
  (PITarget) @keyword)

; Element declaration
(elementdecl
  "ELEMENT" @keyword
  (Name) @tag)

(contentspec
  (_
    (Name) @attribute))

"#PCDATA" @type.builtin

[
  "EMPTY"
  "ANY"
] @constant.builtin

[
  "*"
  "?"
  "+"
] @operator

; Entity declaration
(GEDecl
  "ENTITY" @keyword
  (Name) @constant)

(GEDecl
  (EntityValue) @string)

(NDataDecl
  "NDATA" @keyword
  (Name) @variable.builtin)

; Parsed entity declaration
(PEDecl
  "ENTITY" @keyword
  "%" @operator
  (Name) @constant)

(PEDecl
  (EntityValue) @string)

; Notation declaration
(NotationDecl
  "NOTATION" @keyword
  (Name) @constant)

(NotationDecl
  (ExternalID
    (SystemLiteral
      (URI) @string)))

; Attlist declaration
(AttlistDecl
  "ATTLIST" @keyword
  (Name) @tag)

(AttDef
  (Name) @attribute)

(AttDef
  (Enumeration
    (Nmtoken) @string))

(DefaultDecl
  (AttValue) @string)

[
  (StringType)
  (TokenizedType)
] @type.builtin

(NotationType
  "NOTATION" @type.builtin)

[
  "#REQUIRED"
  "#IMPLIED"
  "#FIXED"
] @constant.builtin

; Entities
(EntityRef) @escape

(CharRef) @escape

(PEReference) @constant

; External references
[
  "PUBLIC"
  "SYSTEM"
] @keyword

(PubidLiteral) @string

(SystemLiteral
  (URI) @link)

; Processing instructions
(XmlModelPI
  "xml-model" @keyword)

(StyleSheetPI
  "xml-stylesheet" @keyword)

(PseudoAtt
  (Name) @attribute)

(PseudoAtt
  (PseudoAttValue) @string)

; Doctype declaration
(doctypedecl
  "DOCTYPE" @keyword)

(doctypedecl
  (Name) @type)

; Tags
(STag
  (Name) @tag)

(ETag
  (Name) @tag)

(EmptyElemTag
  (Name) @tag)

; Attributes
(Attribute
  (Name) @attribute)

(Attribute
  (AttValue) @string)

; Text
(CDSect
  (CDStart) @keyword
  (CData) @raw
  "]]>" @keyword)

(Comment) @comment
