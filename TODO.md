___
### Add
1. Add <Ctrl\>i to **lsp_manager** to list who implements xyz

___
### Change
1. Make **telescope** plugin a generic base to allow query mode additions through plugins

___
### Fix
- Fix in multi-insert mode cursor move issues on UP/DOWN when target line is less than current line.
- Fix in multi-insert mode cursor insert upon <Ctrl\>v and cut upon <Ctrl\>x
- Fix in multi-insert mode cursor move when multiple edits "merge" to same position (prune them)
- Fix <Ctrl\>y/<Ctrl\>z in multi-insert mode being funky with selection edit.
    Maybe lock to current line per mark.
- Fix LSP WS Server to Godot LSP Server communication

___
