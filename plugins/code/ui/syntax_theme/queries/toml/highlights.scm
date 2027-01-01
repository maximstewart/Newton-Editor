; Properties
;-----------
[
  (bare_key)
  (quoted_key)
] @key
(table [(bare_key) (quoted_key) (dotted_key)] @type)
(table (dotted_key [(bare_key) (quoted_key)] @type))
(table_array_element [(bare_key) (quoted_key) (dotted_key)] @type)
(table_array_element (dotted_key [(bare_key) (quoted_key)] @type))

; Literals
;---------
(boolean) @constant.builtin

(comment) @comment

(string) @string
(escape_sequence) @escape

[
  (integer)
  (float)
] @number

[
  (offset_date_time)
  (local_date_time)
  (local_date)
  (local_time)
] @number
