(comment) @comment

(tag_name) @tag
(nesting_selector) @tag
(universal_selector) @tag

"~" @operator
">" @operator
"+" @operator
"-" @operator
"*" @operator
"/" @operator
"=" @operator
"^=" @operator
"|=" @operator
"~=" @operator
"$=" @operator
"*=" @operator

["and" "or" "not" "only"] @keyword

(attribute_selector (plain_value) @string)

(class_name) @attribute
(id_name) @attribute
(namespace_name) @type
(property_name) @property
((property_name) @variable.parameter
 (#match? @variable.parameter "^--"))
((plain_value) @variable.parameter
 (#match? @variable.parameter "^--"))
(feature_name) @property

(pseudo_element_selector (tag_name) @function.builtin)
(pseudo_class_selector (class_name) @function.builtin)
(attribute_name) @attribute

(function_name) @function

"@media" @keyword
"@import" @keyword
"@charset" @keyword
"@namespace" @keyword
"@supports" @keyword
"@keyframes" @keyword
(at_keyword) @keyword
(to) @keyword
(from) @keyword
(important) @keyword

(string_value) @string
(color_value) @number

(integer_value) @number
(float_value) @number
(unit) @type.builtin
