# Python imports
import argparse
import importlib
import logging
import os
import sys
import threading
import time

from pathlib import Path

# Lib imports
from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk

# Application imports



ROOT: Path = Path(__file__).resolve().parent.parent.parent



class ErrorLog(logging.Handler):
    """ Remembers what Newton logs as an error, which includes uncaught exceptions. """

    def __init__(self):
        super(ErrorLog, self).__init__(logging.ERROR)

        self.messages: list[str] = []


    def emit(self, record: logging.LogRecord):
        message = record.getMessage()
        if record.exc_info: message += f": {record.exc_info[1]!r}"

        self.messages.append(message)

    def add_thread_error(self, args):
        """ These don't get logged, so they come from 'threading.excepthook'. """
        self.messages.append( repr(args.exc_value) )
        threading.__excepthook__(args)



class App:
    """ The Newton that's being tested. It runs in this process, so there is only one. """

    _instance = None

    def __init__(self):
        super(App, self).__init__()

        self.errors: ErrorLog = ErrorLog()
        # Note: In milliseconds. So that one can follow what happens if it's shown.
        self.pause: int       = int( os.environ.get("NEWTON_TESTS_PAUSE", 0) )
        self._plugins         = None
        self._create_event    = None

        self._start()


    @classmethod
    def get(cls):
        if not cls._instance: cls._instance = cls()
        return cls._instance

    def _start(self):
        sys.path.insert( 0, str(ROOT / "src") )
        # Note: It's what gives Newton its globals, such as 'settings_manager'.
        importlib.import_module("__builtins__")

        args = argparse.Namespace(
            debug = "false", trace_debug = "true", no_plugins = "false",
            new_tab = "false", file = "default"
        )
        settings_manager.set_starting_args(args, [])
        settings_manager.set_trace_debug(True)
        settings_manager.set_start_load_time()
        logger.addHandler(self.errors)
        threading.excepthook = self.errors.add_thread_error

        from core.window import Window
        from libs.event_factory import Event_Factory
        from plugins import plugins_controller

        self._plugins      = plugins_controller
        self._create_event = Event_Factory.create_event
        self.window        = Window()

        # Note: Nothing answers for the views until one of them had the focus.
        self.wait_for(lambda: self.find_widget("SourceView"), "the editor to show", 20)
        self.focus( self.find_widget("SourceView") )
        self.wait_for(lambda: self.file, "a file to show")

    def wait(self, milliseconds: int = 50):
        """ Lets Newton go on for this long. """
        timed_out = []
        GLib.timeout_add(milliseconds, lambda: timed_out.append(True))

        while not timed_out: GLib.MainContext.default().iteration(True)

    def wait_for(self, condition: callable, what: str = "it", seconds: float = 8):
        """ Lets Newton go on until the condition is met. """
        end = time.monotonic() + seconds

        while not condition():
            if time.monotonic() > end:
                raise AssertionError(f"Waited {seconds} seconds for {what}")

            self.wait(10)

    def wait_until_idle(self):
        """
            Lets Newton finish what it left for when there is nothing else to do, such
            as going to the start of a file that it loaded.
        """
        done = []
        GLib.idle_add( lambda: done.append(True), priority = GLib.PRIORITY_LOW )

        while not done: GLib.MainContext.default().iteration(True)

    def step(self):
        """ After something that one would want to see. """
        if self.pause: self.wait(self.pause)

    def find_widget(self, class_name: str, parent = None):
        """ The first one of the class in there, or in the window. """
        widget = parent or self.window
        if type(widget).__name__ == class_name: return widget
        if not isinstance(widget, Gtk.Container): return None

        for child in widget.get_children():
            found = self.find_widget(class_name, child)
            if found: return found

    def create_event(self, name: str, **fields):
        return self._create_event(name, **fields)

    def emit(self, name: str, **fields):
        self._plugins.emit( self.create_event(name, **fields) )

    def ask(self, name: str, controller: str, **fields):
        event = self.create_event(name, **fields)
        self._plugins.emit_to(controller, event)

        return event.response


    # Plugins
    def _get_row(self, name: str):
        for row in self._plugins.plugins_ui.list_box.get_children():
            box = row.get_children()[0]
            if box.manifest_meta.folder == name: return box

        raise AssertionError(f"There is no plugin called {name}")

    def get_plugin(self, name: str):
        """ Returns None if it isn't loaded. """
        return self._get_row(name).manifest_meta.instance

    def toggle_plugin(self, name: str):
        """ As with the button in the plugins list, so it's only loaded later. """
        button = self._get_row(name).toggle_bttn
        button.set_active( not button.get_active() )

    def load_plugin(self, name: str):
        if self.get_plugin(name): return

        self.toggle_plugin(name)
        self.wait_for(lambda: self.get_plugin(name), f"{name} to load")
        # Note: Plugins get events once they've loaded, and some ask others for more then.
        self.wait(50)

    def unload_plugin(self, name: str):
        if not self.get_plugin(name): return

        self.toggle_plugin(name)
        self.wait(50)


    # Views and files
    def get_views(self) -> list:
        return list( self.ask("get_source_views", "source_views") or [] )

    def get_files(self) -> list:
        return list( self.ask("get_files", "files") )

    def get_paths(self) -> list[str]:
        return [ file.fpath for file in self.get_files() ]

    @property
    def view(self):
        return self.ask("get_active_view", "source_views")

    @property
    def file(self):
        return self.view.command.get_file(self.view) if self.view else None

    @property
    def buffer(self):
        return self.view.get_buffer()

    @property
    def text(self) -> str:
        return get_text(self.buffer)

    @property
    def cursor(self) -> tuple[int, int]:
        """ The line and column, starting at 0. """
        itr = self.buffer.get_iter_at_mark( self.buffer.get_insert() )
        return itr.get_line(), itr.get_line_offset()

    def set_text(self, text: str):
        """ As if the file had been loaded with it, so that it can't be undone. """
        self.buffer.begin_not_undoable_action()
        self.buffer.set_text(text)
        self.buffer.end_not_undoable_action()
        self.buffer.place_cursor( self.buffer.get_start_iter() )
        self.step()

    def set_cursor(self, line: int, column: int = 0):
        itr = self.buffer.get_iter_at_line(line)
        itr.forward_chars(column)
        self.buffer.place_cursor(itr)

    def select(self, start: int, end: int):
        """ Takes offsets in the text. The cursor is at the end. """
        self.buffer.select_range(
            self.buffer.get_iter_at_offset(end), self.buffer.get_iter_at_offset(start)
        )

    def focus(self, view):
        """ A hidden display has no focus, so the view never gets told. """
        view.grab_focus()
        view.emit( "focus-in-event", Gdk.Event.new(Gdk.EventType.FOCUS_CHANGE) )
        self.wait(20)

    def open(self, *paths: Path, view = None):
        """ As when dropping files on a view. """
        (view or self.view)._on_uri_data_received([ Path(path).as_uri() for path in paths ])
        self.wait(50)
        self.wait_until_idle()
        self.step()

    def close_files(self):
        """ Until there is only an empty one. """
        while not ( len(self.get_files()) == 1 and self.file.fpath == "buffer" ):
            self.view.command.exec("close_file")
            self.wait(10)

        self.set_text("")
        self.buffer.set_modified(False)

    def split_view(self):
        """ Returns the new view. Needs 'split_pane'. """
        old = self.get_views()
        self._run_split(self.view, "create_split_view", "\\", False)

        return next( view for view in self.get_views() if not view in old )

    def close_split(self, view):
        self._run_split(view, "close_split_view", "|", True)
        # Note: A hidden display doesn't move the focus on.
        if not self.view in self.get_views(): self.focus( self.get_views()[0] )

    def _run_split(self, view, command: str, key: str, is_shift: bool):
        modifiers = argparse.Namespace(is_shift = is_shift, is_control = True, is_alt = False)
        view.command.exec_with_args(command, view, key, modifiers)
        self.wait(300)



def get_text(buffer) -> str:
    return buffer.get_text(*buffer.get_bounds(), True)
