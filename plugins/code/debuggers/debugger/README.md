# Debugger

A debugger for Newton, set up like IntelliJ's. This plugin has the panel, breakpoints,
and everything else that languages share. Each language has a plugin of its own:

| Plugin | Debugs | Needs |
|---|---|---|
| `python_debugger` | Python | `sudo pacman -S python-debugpy` |
| `cpp_debugger` | C and C++ | `gdb`, and `gcc` or `g++` to run single files |
| `godot_debugger` | GDScript, Godot 4 | The project open in Godot's editor |
| `java_debugger` | Java, and JUnit tests | See [its readme](../java_debugger/README.md) |

Load `debugger` and the ones you want, in any order.


## Use

1. Click right of the line numbers to set a breakpoint.
2. Show the panel with `<Shift><Control>d`, and press Start.
3. When the program stops, its line is highlighted, and values are shown after the
   lines of the function.

Everything else is done with buttons and right clicks:

| To | Do this |
|---|---|
| Go on until a certain line | Right click in it while stopped, "Run to Here" |
| Look into an earlier call | Click on it in the call stack |
| Change a value | Right click on it, "Change Value" |
| Evaluate something | Type it below the variables, and press Enter |
| See it on every stop | Press "Watch" instead of Enter |
| Stop at exceptions | Pick the kinds in the Breakpoints tab, after the first start |

What a language can't do is greyed out.

### Breakpoints
Right click on one to edit it:
- **Condition:** only stops if it's true, such as `total > 10`.
- **Hit count:** only stops at these times of getting there, such as `>= 5`.
- **Log:** writes this to the console instead of stopping, such as `total is {total}`.

A hollow one is disabled, or the debugger couldn't place it. Hover over it for the
reason. In the Breakpoints tab, double click goes to one, and Delete removes it.


## What Start runs

"Current file" runs the file that's open:

| Language | What it runs |
|---|---|
| Python | The file, with the closest `.venv` or `venv`, or else `python3` |
| C, C++ | Just that file, compiled with `-g -O0 -Wall`. `CC` and `CXX` are used if set |
| Godot | The main scene of the project |
| Java | The file's `main` method, or else its JUnit tests |

Files of the project with unsaved changes are saved first.

For anything else, press Edit to add a configuration, and pick it in the list:
- **Program:** in the project, or a full path. It's the script in Python, the compiled
  program in C and C++, the `.java` file in Java, and `project.godot` or a scene in Godot.
- **Build command:** runs first in a shell, such as `make`. The program isn't started
  if it fails. C and C++ projects need one, with `-g` in their flags.
- **Environment:** one `NAME=value` per line.
- **Attach to:** see below. The fields about starting a program don't matter then.


## Attaching to programs that run already

Start the program so that it can be debugged, set "Attach to" of a configuration to its
address, and press Start:

| Language | Start it with |
|---|---|
| Python | `python3 -m debugpy --listen 5678 program.py` |
| C, C++ | `gdbserver localhost:2345 ./program` |
| C, C++, if it runs already | `sudo gdbserver --attach localhost:2345 PID` |
| Java | `java -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=localhost:5005 ...` |

- Stop only disconnects, and the program goes on. So it does if Newton closes.
- To debug its start, have it wait: add `--wait-for-client` after Python's port, or use
  `suspend=y` for Java. `gdbserver` always waits, unless it's used with `--attach`.
- In Python, `debugpy` has to be installed for the Python that runs the program.
- If it runs in a container, its source must be at the same path as on the host.
- **Whoever can reach the port can run code in the program.** Keep it on `localhost`.


## Limits

- One program is debugged at a time.
- The program runs what was there when it started. If a file is edited since, lines can
  be off, and the panel says so.

### Python
- Only your own code is stepped into, not libraries.
- Other processes that the program starts aren't debugged.

### C and C++
- Code of the C++ library isn't stepped into.
- Optimized programs (`-O2`) skip lines, and miss variables.
- `gdbserver` ends with a disconnect if it was used with `--attach`. Start it again to
  attach again.
- Pause does nothing for some attached programs, such as ones that a script started.

### Godot
- The port is taken from the editor's settings, and is 6006 if it isn't set there.
- There's no Step Out, and values can't be changed.
- Before Godot 4.6, only the main scene can be started, and without arguments.
- It can't be given an environment, and programs can't be attached to.
- **Godot 4.4's editor crashes** if a breakpoint is removed or disabled during a run, so save
  your scenes first, or stop the game before. "Run to Here" can do it too, as it removes the
  breakpoint it sets. 4.3, 4.5 and 4.7 are fine.


## Where it's saved

Breakpoints, configurations, watches, and picked exceptions are in
`~/.config/newton/debugger.json`. Nothing is written into your projects. Single C and
C++ files are compiled into `~/.cache/newton/debugger/`.


## What the messages mean

| Message | What to do |
|---|---|
| No debugger is loaded for... | Load the plugin of that language. |
| Save the file first | It has never been saved, so there's nothing to run. |
| debugpy is missing | Install `python-debugpy`. |
| Open ... in Godot's editor first | Open the project there. It's what runs the game. |
| Nothing answers at... | The program isn't running, or wasn't started as described above. |
| Couldn't attach to... | Same. Another debugger could also be attached already. |


## Adding a language

A plugin registers a handler with `RegisterDebugAdapterEvent`. What the handler needs
and can have is described in
[register_debug_adapter_event.py](events/register_debug_adapter_event.py). The server
must speak the [Debug Adapter Protocol](https://microsoft.github.io/debug-adapter-protocol/).
`python_debugger` is the simplest example.
