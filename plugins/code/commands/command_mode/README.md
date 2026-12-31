# Command Mode

Type commands as in nvim. `<Control>i` opens the `:` line at the bottom, and closes it
again. The editor takes no keys or clicks meanwhile. What commands have to say is listed
above the line, until you leave.


## Commands

| Command | What it does |
|---|---|
| `:s/old/new/` | Replaces the first match in the current line |
| `:%s/old/new/g` | Replaces all matches in the file |
| `:5,20s/old/new/g` | Only in those lines |
| `:'<,'>s/old/new/g` | Only in the selected lines |
| `:P s/old/new/g` | Replaces in the project, after showing what changes |
| `:P *.py s/old/new/g` | Only in files that match. `!*.py` leaves them out |
| `:P undo` | Takes back the last replace in the project |
| `:12` | Goes to a line. `$` is the last, and `.+5` is 5 further down |
| `:w`, `:wa` | Saves the file, or all of them |
| `:definition`, `:references`, `:implementations` | From `lsp_manager`, once its client is ready |
| `:help` | Lists the commands |

| Key | What it does |
|---|---|
| Up, Down | Earlier commands |
| Tab | Switches between the line and the output |
| Enter, or double click, on a match | Opens the file there |
| Escape | Stops a search or cancels a question, and otherwise leaves |


## Replacing

- **Flags:** `g` for all matches in a line instead of the first, `i` to ignore case, and
  `c` to be asked for each match. `c` only works in the current file.
- **Old text:** a Python regex, so put a `\` before any of `.^$*+?{}[]|()` to find that
  character itself. It's used on each line by itself, so it can't match across lines.
- **New text:** `\1` to `\9` are the groups of the regex, `\0` is all of the match,
  `\n` starts a new line, and `\t` is a tab. Unlike in nvim, `&` is only an `&`.
- **Slashes:** any other punctuation works too, such as `:s#a/b#c/d#`.

In the project:

- It needs [ripgrep](https://github.com/BurntSushi/ripgrep), for finding the files.
- The project is the folder with `.git` that the current file is in, or else the file's
  own folder.
- Not searched: what git ignores, hidden files, links, binary files, files over 20 MB, and
  files that aren't UTF-8.
- Open files are changed in the editor, so `<Control>z` works in them. They're saved too,
  unless they already had changes that weren't.
- Files that changed after they were listed are left alone, and so are read-only ones.
- `:P undo` only knows the last replace, and only until Newton is closed.


## Adding commands

Other plugins can add commands with events, which exist while this plugin is loaded:

```python
event = Event_Factory.create_event(
    "register_mode_command",
    name    = "hello",
    help    = "Says hello",
    handler = Hello()
)
self.emit(event)
```

```python
class Hello:
    def run(self, request):
        request.show(f"Hello {request.args}")
```

- See [`ModeRequest`](dto/mode_request.py) for what a command gets.
- Register on `RequestModeCommandsEvent` too, for when this plugin is loaded later than
  yours, and send `unregister_mode_command` with the name on unloading.
- `lsp_manager/plugin.py` is an example.
