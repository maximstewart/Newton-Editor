# Python imports
import os
import re
import signal
import socket
import subprocess
import sys

from pathlib import Path
from unittest import mock

# Lib imports

# Application imports
from ..debugger.case import DebuggerCase
from ..harness.requirements import GODOT
from ..lsp.case import LspCase



PROJECT: str  = """config_version=5

[application]

config/name="game"
run/main_scene="res://main.tscn"
config/features=PackedStringArray("{version}")

[editor]

run/main_run_args="--headless"
"""
SCENE: str    = """[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://main.gd" id="1"]

[node name="Main" type="Node2D"]
script = ExtResource("1")
"""
SOURCE: str   = """extends Node2D

var speed := 5
var items  = [1, 2, 3]


func add(list: Array) -> int:
	var total := 0
	for i in list:
		total += i
	return total


func _ready() -> void:
	print("hello from ready")
	var result := add(items)
	print("result ", result)


func _process(_delta: float) -> void:
	speed += 1
"""
ADDING: str   = "total += i"
SETTINGS: str = """[gd_resource type="EditorSettings" format=3]

[resource]
network/debug_adapter/remote_port = {0}
network/language_server/remote_port = {1}
network/debug/remote_port = {2}
"""
# Note: Headless, so it isn't to be found on any display.
UNSET: list[str] = ["DISPLAY", "WAYLAND_DISPLAY", "GDK_BACKEND"]



class Godot(LspCase, DebuggerCase):
    """ With an editor of their own, that has no window. """

    plugins  = ["lsp_manager", "godot_lsp_client", "godot_debugger", "debugger", "symbols_completer"]
    requires = [GODOT]

    def setUp(self):
        super(Godot, self).setUp()

        self.godot   = os.environ.get("GODOT", "godot")
        found        = subprocess.check_output([ self.godot, "--version" ], text = True)
        self.version = re.match(r"\d+\.\d+", found).group()
        self.ports   = self._find_ports()

        settings = Path.home() / ".config" / "godot" / f"editor_settings-{self.version}.tres"
        settings.parent.mkdir(parents = True, exist_ok = True)
        settings.write_text( SETTINGS.format(*self.ports) )

        self.write( "project.godot", PROJECT.format(version = self.version) )
        self.write("main.tscn", SCENE)
        self.path = self.open("main.gd", SOURCE)
        self.addCleanup(self.stop_games)

    def start_editor(self):
        environment = { name: text for name, text in os.environ.items() if not name in UNSET }
        debug, language, remote = self.ports

        with mock.patch.dict(os.environ, environment, clear = True):
            editor = self.run_program(
                self.godot, "--headless", "--editor", "--path", str(self.folder),
                "--dap-port", str(debug), "--lsp-port", str(language),
                "--debug-server", f"tcp://127.0.0.1:{remote}"
            )

        self.app.wait_for(lambda: self._is_up(debug) and self._is_up(language), "Godot", 60)
        self.app.wait(2500)
        return editor

    def _find_ports(self) -> list[int]:
        sockets = [ socket.create_server( ("127.0.0.1", 0) ) for _ in range(3) ]
        ports   = [ item.getsockname()[1] for item in sockets ]
        for item in sockets: item.close()

        return ports

    def _is_up(self, port: int) -> bool:
        try:
            socket.create_connection( ("127.0.0.1", port), 0.2 ).close()
            return True
        except OSError:
            return False

    def get_games(self) -> list[int]:
        """ The processes that the editor has started. """
        return self.find_processes("--remote-debug")

    def stop_games(self):
        # Note: They go on if their editor gets killed.
        for pid in self.get_games(): os.kill(pid, signal.SIGKILL)

    def go_on_until_result(self) -> bool:
        if self.is_stopped(): self.act("start")
        return "result 6" in self.get_console()


    def test_debugging(self):
        self.act("start")
        self.assert_soon(
            lambda: self.status.startswith(f"Open '{self.folder.name}' in Godot's editor"), True
        )

        editor = self.start_editor()
        self.toggle(ADDING)
        self.change(ADDING, condition = "total > 1")
        self.start(ADDING)
        self.assertEqual( self.get_frames(), ["add", "_ready"] )
        self.assertEqual( self.get_value("total"), "0" )
        self.assertFalse( self.panel.toolbar.step_out_bttn.get_sensitive() )
        self.assertFalse( self.session.supports("supportsConditionalBreakpoints") )

        self.go("step_over")
        self.assertEqual(self.status, "Stopped after a step")
        # Note: The editor of 4.4 crashes if one is removed during a run.
        if not self.version == "4.4": self.toggle(ADDING)

        self.app.wait_for(self.go_on_until_result, "the result", 20)
        self.assertTrue( self.get_games() )
        self.stop()
        self.assert_soon(self.get_games, [])

        self.act("start")
        self.wait_until_running()
        self.app.wait(500)
        editor.stop()
        self.wait_until_ended()
        self.assertEqual(self.status, "The debug server stopped")

    def test_code(self):
        self.start_editor()
        # Note: The user can have an editor open, at the port it normally uses.
        client = next(
            module for name, module in sys.modules.items()
            if name.startswith("godot_lsp_client.") and hasattr(module, "EDITOR_PORT")
        )
        with mock.patch.object( client, "EDITOR_PORT", self.ports[1] ):
            self.start_client("gdscript", self.folder)

        buffer = self.app.buffer
        buffer.place_cursor( buffer.get_iter_at_offset( self.app.text.index("add(items)") + 1 ) )
        self.app.view.command.exec("goto_definition")
        self.assert_soon( lambda: self.app.cursor[0], self.find_line("func add") )
