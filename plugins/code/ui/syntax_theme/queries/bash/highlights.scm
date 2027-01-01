[
  (string)
  (raw_string)
  (ansi_c_string)
  (heredoc_body)
  (heredoc_start)
  (heredoc_end)
  (regex)
] @string

(comment) @comment
(number) @number
(file_descriptor) @number

(command_name) @function
((command_name) @function.builtin
 (#match? @function.builtin "^(alias|bg|bind|break|builtin|cd|command|continue|dirs|disown|echo|enable|eval|exec|exit|false|fg|getopts|hash|history|jobs|kill|let|popd|printf|pushd|pwd|read|return|set|shift|shopt|source|test|times|trap|true|type|ulimit|umask|unalias|wait)$"))
(function_definition name: (word) @function)

; Options, such as '-l' or '--all'
((command (word) @variable.parameter)
 (#match? @variable.parameter "^-"))

(variable_name) @key
(special_variable_name) @variable.builtin

; What's run or looked up inside of strings
[
  (command_substitution)
  (process_substitution)
  (expansion)
  (arithmetic_expansion)
] @none
(simple_expansion "$" @key)
(expansion ["${" "}"] @key)
(command_substitution ["$(" ")"] @operator)

[
  "case"
  "declare"
  "do"
  "done"
  "elif"
  "else"
  "esac"
  "export"
  "fi"
  "for"
  "function"
  "if"
  "in"
  "local"
  "readonly"
  "select"
  "then"
  "typeset"
  "unset"
  "until"
  "while"
] @keyword

[
  "&&"
  "||"
  "|"
  "|&"
  ">"
  ">>"
  ">&"
  "&>"
  "<"
  "<<"
  "<<-"
  "<<<"
  "="
  "+="
  "=="
  "!="
  "=~"
] @operator
(test_operator) @operator
