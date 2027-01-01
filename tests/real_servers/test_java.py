# Python imports
import re
import socket

# Lib imports
from gi.repository import Gtk

# Application imports
from ..debugger.case import DebuggerCase
from ..harness.requirements import JAVA_JARS, NEWTON_LSP, PODMAN
from .case import ServerCase
from .newton_lsp import get_bundles



MAIN: str = """
import java.util.*;

public class Main {
    static int add(int a, int b) {
        int total = a + b;
        return total;
    }

    public static void main(String[] args) throws Exception {
        List<String> items = new ArrayList<>(List.of("x", "y"));
        for (int i = 0; i < 5; i++) {
            add(i, 10);
        }
        String line = new Scanner(System.in).nextLine();
        System.out.println("got " + line);
        for (String item : items) System.out.println(item);
        throw new IllegalStateException("the end");
    }
}
"""
RETURN: str = "return total"

LOOP: str   = """
public class Loop {
    static int twice(int n) {
        int total = n * 2;
        return total;
    }

    public static void main(String[] args) throws Exception {
        for (int n = 1; ; n++) {
            twice(n);
            System.out.println("tick " + n);
            Thread.sleep(200);
        }
    }
}
"""

TESTS: str  = """
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

public class ThingTest {
    @Test
    void adds() {
        int sum = 1 + 2;
        assertEquals(3, sum);
    }

    @Test
    void fails() {
        assertEquals(5, 4);
    }
}
"""


NOT_OPEN: str = "is not open"



class Java(ServerCase, DebuggerCase):
    """ The first start of jdtls takes a while. """

    plugins  = [
        "lsp_manager", "java_lsp_client", "partagaz", "java_debugger", "debugger",
        "tree_sitter", "symbols_completer"
    ]
    requires = [PODMAN, NEWTON_LSP, JAVA_JARS]

    def start_java(self, name: str, content: str):
        self.server.add_bundles()
        path = self.open(name, content)
        self.start_server("java", 90)
        self.app.wait_for(
            lambda: any("ServiceReady" in text for _, _, text in self.get_log()), "jdtls", 90
        )

        return path

    def open_library(self):
        """ It's in no file, so the server is asked for the code. """
        self.find("goto_definition", "ArrayList<>", 2)
        self.app.wait_for(lambda: "public class ArrayList" in self.app.text, "its source", 30)
        self.app.wait(300)

    def _check_errors(self):
        # Note: jdtls says so for each project that it makes, and it's fine after.
        messages = self.app.errors.messages
        messages[:] = [ text for text in messages if not NOT_OPEN in text ]
        super(Java, self)._check_errors()

    def get_programs(self) -> list[str]:
        """ The commands of those that run in the container. """
        lines = self.server.get_output("ps", "-eo", "args").splitlines()
        return [ line for line in lines if "jdwp" in line ]


    def test_code(self):
        path = self.start_java("Main.java", MAIN.replace("got ", "got \" + nope + \""))
        self.app.wait_for(
            lambda: any( "nope" in text for text in self.get_findings() ), "its findings", 60
        )

        self.find("goto_definition", "add(i, 10)")
        self.wait_for_cursor( path, self.find_line("static int add") )

        self.open_library()

    def test_debugging(self):
        self.start_java("Main.java", MAIN)
        self.stop_at("java", "uncaught")
        self.toggle(RETURN)
        self.change(RETURN, condition = "a == 3")
        self.act("start")
        self.wait_until_stopped(RETURN, 60)
        self.assertEqual( self.get_value("total"), "13" )
        self.assertEqual( self.evaluate("a * 100 + total"), "313" )
        self.assertIn( "cannot be resolved", self.evaluate("nope") )
        self.go("step_out")
        self.assertTrue( self.get_frames()[0].startswith("Main.main") )

        self.act("start")
        self.wait_until_running()
        self.answer("typed")
        self.wait_for_console("got typed")
        self.wait_until_stopped()
        self.assertIn("the end", self.status)
        self.finish()
        self.assertEqual(self.status, "Ended")
        self.assert_soon(self.get_programs, [])

    def test_breakpoints_in_libraries(self):
        path = self.start_java("Main.java", MAIN)
        self.open_library()

        line = self.find_line("public E next()") + 2
        self.toggle(line)
        rows = [ row[1] for row in self.panel.breakpoints_tab.store ]
        self.assertEqual( rows, [ f"ArrayList.java:{line + 1}" ] )

        self.app.open(path)
        self.act("start")
        self.wait_for_console("JAVA_TOOL_OPTIONS")
        self.answer("x")
        self.wait_until_stopped(line, 60)
        self.assertIn("class ArrayList", self.app.text)
        self.stop()
        self.assert_soon(self.get_programs, [])

    def test_junit(self):
        jar = next( get_bundles().glob("junit-platform-console*.jar") )
        self.write("lib/junit.jar", jar.read_bytes())
        self.start_java("ThingTest.java", TESTS)

        self.act("start")
        self.wait_until_ended(90)
        self.assertEqual( self._get_counts(), (1, 1), self.status )

        # Note: Only the one at the line, as with the right click menu.
        menu   = Gtk.Menu()
        line   = self.find_line("int sum")
        editor = self.debugger.editor
        editor.get_clicked_line = lambda view: line
        self.addCleanup(delattr, editor, "get_clicked_line")
        self.debugger.add_menu_items(self.app.buffer, menu)
        self.assertEqual( menu.get_children()[0].get_label(), "Debug Test Here" )
        self.toggle("assertEquals(3")
        menu.get_children()[0].activate()
        self.wait_until_stopped("assertEquals(3", 60)
        self.assertEqual( self.get_value("sum"), "3" )
        self.finish()
        self.assertEqual( self._get_counts(), (1, 0) )

    def test_attaching(self):
        path = self.start_java("Loop.java", LOOP)
        with socket.create_server( ("127.0.0.1", 0) ) as free: port = free.getsockname()[1]

        self.server.get_output("javac", "-g", "-d", "/loop", str(path))
        program = self.run_program( *self.server.get_command(
            "java",
            f"-agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:{port}",
            "-cp", "/loop", "Loop"
        ) )
        # Note: Stopping podman alone would leave it running in the container.
        self.addCleanup(self.server.get_output, "pkill", "-f", "/loop")
        self.app.wait_for(lambda: program.count("tick"), "the program", 30)

        self.add_configuration(adapter = "java", address = f"localhost:{port}")
        self.toggle(RETURN)
        self.act("start")
        self.wait_until_stopped(RETURN, 60)
        self.assertEqual( int(self.get_value("total")), 2 * int(self.get_value("n")) )
        self.stop()
        self.assertEqual(self.status, "Disconnected")
        count = program.count("tick")
        self.app.wait_for(lambda: program.count("tick") > count + 3, "it to go on")

    def _get_counts(self) -> tuple[int, int]:
        """ How many tests were fine, and how many failed. """
        text = self.get_console()
        return tuple(
            int( re.search(rf"(\d+) tests {kind}", text).group(1) )
            for kind in ("successful", "failed")
        )
