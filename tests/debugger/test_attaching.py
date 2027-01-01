# Python imports
import socket
import sys

# Lib imports

# Application imports
from ..harness.requirements import COMPILER, DEBUGPY, GDB, GDBSERVER
from .case import DebuggerCase, Program
from .programs import compile_program



PYTHON: str = """
import time

def work(n):
    total = n * 2
    return total

n = 0
while True:
    n += 1
    work(n)
    print("tick", n, flush = True)
    time.sleep(0.1)
"""
CPP: str    = """
#include <cstdio>
#include <unistd.h>
#include <sys/prctl.h>

int work(int n) {
    int total = n * 2;
    return total;
}

int main() {
    prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY);
    for (int n = 1; ; n++) {
        work(n);
        printf("tick %d\\n", n);
        fflush(stdout);
        usleep(100000);
    }
}
"""
RETURN: str = "return total"



class AttachCase(DebuggerCase):
    adapter: str = ""

    def setUp(self):
        super(AttachCase, self).setUp()

        with socket.create_server( ("127.0.0.1", 0) ) as free:
            self.port = free.getsockname()[1]

        self.configuration = None

    def attach(self, line: str = None):
        """ Runs until the line, if there is one. """
        if not self.configuration:
            self.configuration = self.add_configuration(
                adapter = self.adapter, address = f"localhost:{self.port}"
            )

        self.act("start")
        self.wait_until_stopped(line) if line else self.wait_until_running()

    def assert_goes_on(self, program: Program):
        count = program.count("tick")
        self.app.wait_for(
            lambda: program.count("tick") > count + 3, "the program to go on", 15
        )



class AttachingToPython(AttachCase):
    requires = [DEBUGPY]
    adapter  = "python"

    def setUp(self):
        super(AttachingToPython, self).setUp()
        self.path = self.open("server.py", PYTHON)

    def start_program(self, *options: str) -> Program:
        program = self.run_program(
            sys.executable, "-m", "debugpy", "--listen", str(self.port), *options, str(self.path)
        )
        # Note: Connecting to find out would count as a debugger.
        port    = f":{self.port:04X} "
        self.app.wait_for(
            lambda: any( port in line for line in open("/proc/net/tcp") ), "debugpy to listen"
        )
        return program


    def test_it_goes_on_without_us(self):
        program = self.start_program()
        self.app.wait_for(lambda: program.count("tick"), "the program")

        self.toggle(RETURN)
        self.attach(RETURN)
        first = int( self.get_value("n") )
        self.resume(RETURN)
        self.assertGreater(int( self.get_value("n") ), first)
        self.go("step_out")
        self.assertEqual( self.get_frames(), ["<module>"] )

        self.stop()
        self.assertEqual(self.status, "Disconnected")
        self.assert_goes_on(program)

        # Note: As when Newton gets closed.
        self.attach(RETURN)
        self.session.kill()
        self.assertEqual(self.status, "Disconnected")
        self.assert_goes_on(program)

    def test_pausing(self):
        program = self.start_program()
        self.attach()
        self.app.wait(300)
        self.go("pause")
        self.stop()
        self.assert_goes_on(program)

    def test_waiting_for_us(self):
        program = self.start_program("--wait-for-client")
        self.app.wait(500)
        self.assertEqual(program.count("tick"), 0)
        self.toggle(RETURN)
        self.attach(RETURN)
        self.assertEqual( self.get_value("n"), "1" )

        program.stop()
        self.wait_until_ended()
        self.assertEqual(self.status, "Ended")

    def test_nothing_there(self):
        self.add_configuration(adapter = "python", address = f"localhost:{self.port}")
        self.act("start")
        self.wait_until_ended()
        self.assertIn("Nothing answers at", self.status)
        self.assertIn("--listen", self.status)

    def test_addresses(self):
        options = self.debugger.launcher._options
        for text, address in [
            ( " 5678 ", ("localhost", 5678) ), ( ":5", ("localhost", 5) ),
            ( "h.x:7", ("h.x", 7) ), ( "[::1]:8", ("::1", 8) )
        ]:
            self.assertEqual( options._to_address(text), address )



class AttachingToCpp(AttachCase):
    plugins  = ["cpp_debugger", "debugger"]
    requires = [GDB, GDBSERVER, COMPILER]
    adapter  = "cpp"

    def setUp(self):
        super(AttachingToCpp, self).setUp()

        self.path    = self.open("server.cpp", CPP)
        self.program = compile_program(self.path)

    def start_server(self, *command: str) -> Program:
        server = self.run_program("gdbserver", *command)
        self.app.wait_for(lambda: server.count("Listening on port"), "gdbserver")

        return server


    def test_from_its_start(self):
        server = self.start_server( f"localhost:{self.port}", str(self.program) )
        self.toggle(RETURN)
        self.attach(RETURN)
        self.assertEqual( self.get_value("total"), "2" )
        self.resume(RETURN)
        self.assertEqual( self.get_value("n"), "2" )
        self.go("step_out")
        self.assertEqual( self.get_frames(), ["main"] )

        self.stop()
        self.assertEqual(self.status, "Disconnected")
        self.assert_goes_on(server)
        self.assert_no_processes("gdb -q")

    def test_one_that_runs_already(self):
        program = self.run_program( str(self.program) )
        self.start_server( "--attach", f"localhost:{self.port}", str(program.pid) )
        self.attach()
        self.assert_goes_on(program)
        self.toggle(RETURN)
        self.wait_until_stopped(RETURN)
        self.session.kill()
        self.assert_goes_on(program)
        self.assert_no_processes("gdb -q")

    def test_nothing_there(self):
        self.add_configuration(adapter = "cpp", address = f"localhost:{self.port}")
        self.act("start")
        self.wait_until_ended()
        self.assertIn("Couldn't attach to 'localhost:", self.status)
        self.assert_no_processes("gdb -q")
