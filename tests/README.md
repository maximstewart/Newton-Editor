# Tests

They start a real Newton with the plugins from this repo, press its buttons, and run its
commands. Each module gets a hidden display and a home folder of its own, so your settings
and open files aren't touched.

```
python3 tests                       all but the slow ones
python3 tests --all                 also those with real language servers
python3 tests command_mode          only modules with this in their name
python3 tests core -k reopening     only tests with this in their name
python3 tests --show lsp.test_dialog
```

| Option | What it does |
|---|---|
| `-s`, `--show` | Shows Newton in a window while it's tested, one module at a time |
| `-p`, `--pause` | How many milliseconds to wait after each step with `--show`. 400 if not given |
| `-k` | Only tests with this in their name. Can be given several times |
| `-j`, `--jobs` | How many modules to run at the same time |
| `-a`, `--all` | Also runs `real_servers`. Naming it does too: `python3 tests real_servers` |
| `-l`, `--list` | Lists the modules |
| `-v`, `--verbose` | Prints all output, also of tests that pass |
| `--keep` | Keeps the home folders, to look at the files in them |


## What they need

Tests that need something that's missing are skipped, and the end of the output says how
to install it. For all at once:

- **Arch:** `sudo pacman -S --needed gtk3 libappindicator xorg-server-xephyr xorg-server-xvfb openbox xdotool ripgrep git neovim python-debugpy gdb gcc`
- **Debian, Ubuntu:** `sudo apt install libgtk-3-bin gir1.2-appindicator3-0.1 xserver-xephyr xvfb openbox xdotool ripgrep git neovim python3-debugpy gdb gdbserver g++`

Folding and `syntax_theme` also need the compiled files of `tree_sitter`, which aren't in git.

`test_keys` modules press real keys, which takes an X display. Without Xvfb they run in a
Xephyr window, which pops up for that long.


### Real servers
The modules in `real_servers` take a few minutes, and need more:

- **Python and Java:** podman, and Newton-LSP's image as `newton-lsp`. They start a container
  of their own and remove it after, so one that you have running isn't touched. Debugging Java
  also needs the two jars from the readme of `java_debugger`.
- **Godot:** version 4 as `godot`, or its path in `GODOT`. It runs without a window.


## Adding tests

Any `test_*.py` in here is found by itself:

```python
from tests.harness.cases import NewtonCase


class Comments(NewtonCase):
    plugins = ["commentzar"]

    def test_toggling(self):
        self.app.open( self.write("a.py", "x = 1\n") )
        self.app.view.command.exec("keyboard_tggl_comment")
        self.assert_one_undo("x = 1\n", "# x = 1\n")
```

- No plugin is loaded unless it's listed in `plugins`, whatever its manifest says.
- Tests start with one empty file, and `self.folder` is an empty folder for each of them.
- Newton only goes on while a test waits, with `self.app.wait_for(condition, "what for")`.
- A test fails if Newton logs an error. `self.expect_error("text")` is for those on purpose.
- `requires` lists what has to be installed, from `harness/requirements.py`.
- `KeysCase` has real keys and clicks. The module's name has to start with `test_keys`.
- `lsp/case.py` has a language server that answers with what the test tells it to.
- `PartagazCase` in `lsp/partagaz_case.py` starts with a connected client, and reads what
  Partagaz lists. `CompletionCase` in `lsp/completion_case.py` reads the popup.
  `SymbolsCase` in `symbols/case.py` lists a project's symbols at a place marked with `^`.
  `NavigationCase` in `symbols/navigation_case.py` finds what's at a line marked with `@name`.
  `TelescopeMixin` in `telescope/case.py` does the same for Telescope.
- `DebuggerCase` in `debugger/case.py` sets breakpoints, runs programs, and reads the panel.
