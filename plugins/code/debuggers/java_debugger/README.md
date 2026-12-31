# Java Debugger

Debugs Java from Newton's debugger panel. There is no debug server to install on
the host: jdtls does the debugging, with Microsoft's
[java-debug](https://github.com/microsoft/java-debug) loaded into it. As jdtls
runs in the Newton-LSP container, so does your program.


## How it fits together

```
 Host                                             Newton-LSP container
+-----------------+                              +---------------------------------+
| Newton          |                              |                                 |
|   lsp_manager   | -- websocket, port 9999 ---> | bridge -> jdtls with java-debug |
|   debugger      | -- podman exec, relay.py --> | java-debug's random port        |
|   console       | -- podman exec, java ------> | your program                    |
+-----------------+                              +---------------------------------+
```

1. Through the running Java client, jdtls finds the main class, builds the
   project, tells the classpath, and starts a debug server.
2. That server gets a random port inside the container, which isn't published. So
   `relay.py` is run in there with `podman exec`, and passes the messages on.
3. The server asks for the program to be run in a terminal. That's a second
   `podman exec`, in the debugger's console, so the program can read input.

The container is found by the port that the Java client connects to. If no podman
container has that port, everything is run on the host instead. That's meant for a
Newton-LSP without a container, and hasn't been tested.


## Setup

1. Put `com.microsoft.java.debug.plugin-<version>.jar` in
   `~/.config/lsps/jdtls/bundles/`. It's on
   [Maven Central](https://repo1.maven.org/maven2/com/microsoft/java/com.microsoft.java.debug.plugin/).
2. Have its full path in `bundles`, in
   `java_lsp_client/config/lsp-server-config.json`. It's set to version 0.53.1, so
   **change it there too if you use another version**.
3. Load these plugins: `lsp_manager`, `java_lsp_client`, `debugger`, and
   `java_debugger`.

The container must have `~/.config/lsps` and your projects mounted **at the same
paths as on the host**. Breakpoints, the classpath, and the jar all rely on it. It
also needs `python3` and `pkill`, which the Newton-LSP image has.


## Use

1. Start the Java client in the LSP Manager, with your project's folder.
2. Open the `.java` file that has the `main` method.
3. Set breakpoints, and press Start.

In a saved configuration, the program is that same `.java` file, not a class name.
Its arguments go to the program. Options for Java itself can be set in the
environment, such as `JDK_JAVA_OPTIONS=-Xmx512m`.


## Quirks

### The program runs in the container
- It only sees what's mounted, and uses the container's JDK.
- Programs with a window don't work, as there is no display.
- Ports that it opens can't be reached from the host, unless they're published.
- `Picked up JAVA_TOOL_OPTIONS: ...` at the start of the output comes from a
  variable that the container is started with. It's harmless.

### Memory
On a podman machine, all containers share the memory of its VM. jdtls, the other
language servers, and your program all have to fit. If it runs out, jdtls gets
killed, and the LSP log says `Language server stopped: ended by SIGKILL`. To give
the VM more, which **stops all of its containers**:

```
podman machine stop
podman machine set --memory 8192
podman machine start
```

If the container is started with `-m 4G`, that limit has to be raised as well.

### Files changed outside Newton
Before each start, jdtls is told which files were changed by others, such as by
`git pull`. It goes through them one by one, and builds after each, so the first start
after a big change can take longer. After 30 seconds, the program is started anyway,
and can then still be old code. Starting it again helps.

If something is off regardless, restart the Java client.

### Errors in the code
The program is started even if the project has errors, as they can be in files that
don't matter to it. If they do, Java prints `Unresolved compilation problem`.

### Loose files
- They're compiled into a `bin` folder in the workspace, which is what `outputPath`
  in the client's config is set to.
- Don't put full paths in `sourcePaths` of that config. jdtls then refuses to set up
  a project for loose files, and there's no classpath to run them with.

### Exceptions
- What to stop at is picked in the Breakpoints tab, after the first run.
- "Caught" also stops at those that Java's own code throws. Only its class loaders
  are left out, as they'd stop it on every start.

### Stepping and the call stack
- Stepping skips Java's own packages: `java`, `javax`, `jdk`, `sun`, and `com.sun`.
- Calls in libraries are listed, but can't be opened.

### The end of the program
- The panel only says "Ended". java-debug always tells an exit code of 0, even after
  an uncaught exception. That one is printed in the console.
- Ending `podman exec` doesn't end what it started. So the program is ended with
  `pkill` in the container, by the debug address in its command. If Newton crashes,
  `relay.py` notices, and has the server end it.

### Not supported
- JUnit tests.
- Attaching to a program that's already running.
- Applying edits while it runs. Stop it, and start it again.
- More than one `main` per file: the first one found is used.


## What the messages mean

| Message | What to do |
|---|---|
| Start the Java client first... | Start it in the LSP Manager, and wait until it's ready. |
| The Java client can't debug... | The jar wasn't loaded. Check its path in `bundles`, then restart the client. |
| The Java client runs for another folder... | The file isn't in the client's folder. Restart the client with the right one. |
| The container of the language server has no... | The file's folder isn't mounted. Move the project, or mount it. |
| There's no main method in... | Open the file that has it. If it does have one, jdtls may still be loading. |
| The Java client doesn't have ... in a project | jdtls has no classpath for it. See "Loose files", or check the LSP log. |
| The language server couldn't build the project | The LSP log tells why. |
