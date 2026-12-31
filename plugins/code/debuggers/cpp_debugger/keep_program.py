"""
    Has gdb let go of a program that it's attached to, however gdb ends. It would kill
    one that 'gdbserver' has started, and leave others stopped. This is run by gdb, so
    it can't import anything of ours.
"""

# Python imports
from importlib import import_module

# Lib imports
import gdb

# Application imports



# Note: Importing it the usual way gets something else of the same name.
server  = import_module("gdb.dap.server")
execute = server.exec_and_log



def detach(event = None):
    if not gdb.selected_inferior().pid: return

    try:
        # Note: Takes the breakpoints out of it too.
        gdb.execute("detach", to_string = True)
    except gdb.error:
        # Note: Such as if the connection is gone.
        ...

def finish():
    detach()
    execute("quit")

def leave():
    if not any( thread.is_running() for thread in gdb.selected_inferior().threads() ):
        finish()
        return

    # Note: In case it can't be stopped. It would crash at them without gdb.
    gdb.execute("delete")

    # Note: It can only be let go of while it's stopped.
    gdb.events.stop.connect( lambda event: gdb.post_event(finish) )
    gdb.execute("interrupt")

def execute_or_leave(command: str):
    leave() if command == "quit" else execute(command)



# Note: Its server quits after a disconnect, and if Newton is gone.
server.exec_and_log        = execute_or_leave
server._disconnect_or_kill = lambda terminate: None

# Note: For when gdb is told to end in another way.
gdb.events.gdb_exiting.connect(detach)
