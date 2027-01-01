# Newton
A Python + Gtk 3 based quasi-IDE.

### Note
[TODO](TODO.md)

### Building
`tools/build` compiles `src`, zips it to `build/newton.zip`, and asks if it should be moved to
`/opt/newton.zip`.

### Testing
Starts Newton on a hidden display, with isolated settings and tests it.

```
python3 tests                 # all tests but the slow ones
python3 tests --all           # also those with real language servers
python3 tests command_mode    # only some
python3 tests --show core     # watch it in a window
python3 tests --list          # what there is
```

Tests are skipped if they need something that isn't installed and the output says how to
install it. See [tests/README.md](tests/README.md) for all options and how to add tests.

### Images
![1 Newton default view.](images/pic1.png)
![2 Newton split pane view.](images/pic2.png)
![3 Newton search and replace shown.](images/pic3.png)
![4 Newton displaying inline colors.](images/pic4.png)
![5 Newton as transparent with youtube playing below it.](images/pic5.png)
![6 Newton with plugins menu show as well as markdown preview shown.](images/pic6.png)
