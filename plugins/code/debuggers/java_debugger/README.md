# Java Debugger

Debugs Java from Newton's debugger panel. How to use that is in
[its readme](../debugger/README.md). There is no debug server to install on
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
3. For JUnit tests, put `junit-platform-console-standalone-<version>.jar` in the same
   folder. It's found by its name, and the latest one is used, so it isn't set
   anywhere. It's on
   [Maven Central](https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/)
   too. Version 1.14.5 was tested with projects that use JUnit 4, 5, and 6.
4. Load these plugins: `lsp_manager`, `java_lsp_client`, `debugger`, and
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


### JUnit tests
- Right click in a test, and pick "Debug Test Here". Outside of a test method, it runs
  all of the class.
- Start runs all tests of the file, if it has no `main` method. So does a saved
  configuration for it. Its arguments then go to JUnit's
  [console launcher](https://docs.junit.org/current/user-guide/#running-tests-console-launcher),
  such as `--include-tag=fast`.
- The results are printed in the console.

### Programs that run already
1. Start the program with its debug port open:
   ```
   java -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=localhost:5005 ...
   ```
   With `suspend=y`, it waits until something attaches, so its start can be debugged too.
   Maven can pass it on, such as with `-Dspring-boot.run.jvmArguments="..."`.
2. Add a configuration with Edit, and set "Attach to" to `localhost:5005`.
3. Pick it, and press Start. Stop only disconnects, and the program goes on.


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
- In tests, only failed assertions can be stopped at, with "Caught". JUnit has other
  exceptions itself while it starts. If a test fails by another one, the console tells
  where it was thrown.

### Stepping and the call stack
- Stepping skips Java's own packages: `java`, `javax`, `jdk`, `sun`, and `com.sun`.
  Those of JUnit and Hamcrest are skipped too.
- Calls in libraries can be opened by clicking on them. jdtls has their source, from the
  JDK or a jar that it downloads from Maven Central. That can take some seconds.
- If there is no source, it's decompiled. The lines then don't match what runs, so
  none is highlighted.
- In tests, calls of JUnit itself can show the wrong line. The jar that runs them has
  another version than the project's, which is the one that gets shown.
- Library code is shown in a tab without a file, which can't be edited.

### Breakpoints in library code
- They can be set in any library code that has its source, whether it was opened from the
  call stack or with "go to definition". They're saved like all others.
- They can't be set in decompiled code.
- Java itself uses its own classes a lot. A breakpoint in `ArrayList.add` stops several
  times before your program even starts, so give it a condition.
- They belong to that version of the library. After an update, set them again.

### Attaching
- `localhost` is the host if something listens on that port there, and otherwise the
  container that jdtls runs in. So both work, but the host comes first.
- From the container, the host is `host.containers.internal`. On a podman machine, that
  reaches programs that only listen on `localhost`. With podman right on the host, they
  may have to listen on `*:5005`, which lets **anyone on the network run code** in them.
- Nothing is built. If the code was changed after the program was, lines can be off.
- The program's output and input stay in its own terminal.
- Java takes one debugger at a time.

### The end of the program
- The panel only says "Ended". java-debug always tells an exit code of 0, even after
  an uncaught exception. That one is printed in the console.
- Ending `podman exec` doesn't end what it started. So the program is ended with
  `pkill` in the container, by the debug address in its command. If Newton crashes,
  `relay.py` notices, and has the server end it.

### Tests
- The launcher's jar comes first on the classpath, so tests run with its JUnit
  version, not with the project's.
- Module settings (`module-info.java`) are ignored for tests.
- What Maven's Surefire is set to in the `pom.xml` isn't used.
- Test methods from a parent class only run with all of the class.

### Not supported
- Other test libraries, such as TestNG.
- Applying edits while it runs. Stop it, and start it again.
- More than one `main` per file: the first one found is used.


## What the messages mean

| Message | What to do |
|---|---|
| Start the Java client first... | Start it in the LSP Manager, and wait until it's ready. |
| The Java client can't debug... | The jar wasn't loaded. Check its path in `bundles`, then restart the client. |
| The Java client runs for another folder... | The file isn't in the client's folder. Restart the client with the right one. |
| The container of the language server has no... | The file's folder isn't mounted. Move the project, or mount it. |
| There's no main method or JUnit test in... | Open the file that has it. If it does have one, jdtls may still be loading. |
| Tests need the ... jar | See step 3 of the setup. |
| Couldn't attach to... | The program doesn't run, was started without the `-agentlib` option, or already has a debugger. |
| The Java client doesn't have ... in a project | jdtls has no classpath for it. See "Loose files", or check the LSP log. |
| The language server couldn't build the project | The LSP log tells why. |
