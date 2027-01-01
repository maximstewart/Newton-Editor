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
| `/pattern`, `?pattern` | Selects the next or previous match. `/` alone repeats |
| `:5,10d` | Deletes lines |
| `:5,10m 20`, `:5,10t 20` | Moves or copies lines to after line 20. `0` is the start |
| `:g/pattern/d`, `:v/pattern/d` | Deletes the lines that match, or all others |
| `:g/pattern/s/old/new/g` | Replaces only in lines that match |
| `:sort` | Sorts lines. `n` is by number, `i` ignores case, `u` drops duplicates, and `:sort!` reverses |
| `:!make` | Runs a shell command, and lists its output |
| `:%!sort` | Replaces lines with what a shell command makes of them |
| `:e path` | Opens a file, or starts a new one. `:e!` reloads the current one |
| `:w`, `:wa` | Saves the file, or all of them |
| `:q`, `:wq` | Closes the file, or saves it first. `:q!` drops unsaved changes |
| `:bn`, `:bp` | Next or previous open file |
| `:definition`, `:references`, `:implementations` | From `symbols_completer`, also as Ctrl+G, Ctrl+J, and Ctrl+Shift+J. A language server answers if one runs |
| `:filetype sh` | Sets what the file is in, until it's closed. The popup lists the types. `:filetype auto` detects it again, and `:filetype` alone shows the current one. Also in the right click menu |
| `:transparency 80` | Sets the background, from `0` for see-through to `100` for solid. `:transparency` alone shows the current one |
| `:help` | Lists the commands |

| Key | What it does |
|---|---|
| Up, Down | Earlier commands, or through the popup while it's open |
| Tab | Takes what's selected in the popup, and otherwise switches between the line and the output |
| Enter, or double click, on a match | Opens the file there |
| Enter | Takes what's selected in the popup, and otherwise runs the line |
| Escape | Closes the popup, stops a search or shell command, or cancels a question, and otherwise leaves |


## Popup

Typing shows what fits above the line:

- **Commands** that start with what's typed, with what they do.
- **Paths** after `:e`, and for the last word of `:!` commands: the folder, and what's in
  it. Taking a folder goes on in there. Type a `.` for hidden files.
- The popup's first row is selected as you type. Enter runs the line right away if it already
  ends with one of the rows, so `:w` always saves, or if you haven't started typing one, as in
  `:!ls src/`. Press Escape first to run something else that a row starts with, such as
  `:e new` next to a `newer.py`.
- Names are written for the shell in `:!`, such as with a `\` before spaces.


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


## Lines

- `5,20`, `%`, and `'<,'>` go before any command that works on lines, not only `s`.
- Without them, `d`, `m`, `t`, and `s` take the current line, and `g`, `v`, and `sort` the
  whole file.
- Each command is one undo step.
- With more than 10 separate places to change, the whole text is replaced. Breakpoints
  then stay on their line numbers instead of their text.
- Deleted lines aren't put on the clipboard.


## Shell commands

- They run in your `$SHELL`, in the project folder. That's also where `:e` paths start.
- They have no terminal and can't ask for anything, so `vim` or `sudo` won't work.
- Escape, leaving command mode, or the next command stops them, with all they started.
- The output keeps the last 5,000 lines.
- `:%!command` leaves the text alone if the command fails.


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

- An optional `get_values()` lists what can go after the command, for the popup, as tuples
  of the text and a description.
- See [`ModeRequest`](dto/mode_request.py) for what a command gets.
- Register on `RequestModeCommandsEvent` too, for when this plugin is loaded later than
  yours, and send `unregister_mode_command` with the name on unloading.
- `symbols_completer/plugin.py` is an example.
