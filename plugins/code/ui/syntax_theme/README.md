# Syntax Theme

Colors code by what tree-sitter makes of it, with a theme of its own. Newton's
`syntax_theme` setting isn't touched, and is used again once this is unloaded.

- `:theme dracula` in command mode, or `Syntax Theme` in the right click menu, sets the theme.
- `:theme off` goes back to Newton's own style, and `:theme on` to the last theme. Both this
  and the theme are kept in `~/.config/newton/syntax_theme.json`.
- Needs the `tree_sitter` plugin, with the `languages.so` that its
  `languages/scripts/build.sh` makes. Without it, and for languages that aren't in
  [`queries`](queries), GtkSource finds what to color, with the theme's colors.
- Files over 2 MB are left to GtkSource too.


## Adding a theme
Put a file like [`themes/one-dark.json`](themes/one-dark.json) next to it. Its name is what
the command goes by. It needs all of the same names, each with any of `color`, `bold`, and
`italic`. Colors can be see-through, such as `rgba(76, 87, 103, 0.19)`.


## Adding a language
1. Add its grammar to `build.sh` of `tree_sitter`, run it, and move `languages.so` up.
2. Put a `highlights.scm` into `queries/<grammar>`. Names after an `@` are those of the
   themes, and `@none` is normal text. If several fit to the same code, the last one is used.
3. If GtkSource calls the language something else, add that to `NAMES` in
   [`syntax/grammars.py`](syntax/grammars.py).

An `injections.scm` tells which parts are in another language, as in `queries/html`.
