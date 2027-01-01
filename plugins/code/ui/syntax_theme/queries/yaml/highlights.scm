(boolean_scalar) @constant.builtin

(null_scalar) @constant.builtin

[
  (double_quote_scalar)
  (single_quote_scalar)
  (block_scalar)
  (string_scalar)
] @string

[
  (integer_scalar)
  (float_scalar)
] @number

(comment) @comment
(escape_sequence) @escape

[
  (anchor_name)
  (alias_name)
] @variable.builtin

(tag) @type

[
  (yaml_directive)
  (tag_directive)
  (reserved_directive)
] @keyword

(block_mapping_pair
  key: (flow_node
    [
      (double_quote_scalar)
      (single_quote_scalar)
    ] @key))

(block_mapping_pair
  key: (flow_node
    (plain_scalar
      (string_scalar) @key)))

(flow_mapping
  (_
    key: (flow_node
      [
        (double_quote_scalar)
        (single_quote_scalar)
      ] @key)))

(flow_mapping
  (_
    key: (flow_node
      (plain_scalar
        (string_scalar) @key))))

["|" ">"] @operator
