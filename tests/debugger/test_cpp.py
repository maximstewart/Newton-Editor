# Python imports
import os

from unittest import mock

# Lib imports

# Application imports
from ..harness.requirements import COMPILER, GDB
from .case import DebuggerCase



SOURCE: str = """
#include <iostream>
#include <vector>
#include <string>

struct Point { int x; double y; };

int add(int first, const std::vector<int>& items) {
    int total = first;
    for (int i : items) {
        total += i;
    }
    return total;
}

int main(int argc, char** argv) {
    std::string name;
    Point point{1, 2.5};
    int result = add(1, {1, 2, 3});
    std::cout << "name? " << std::flush;
    std::getline(std::cin, name);
    std::cout << "hello " << name << std::endl;
    return point.x + 2;
}
"""
ADDING: str = "total += i"

CRASH: str  = """
#include <math.h>
#include <stdio.h>

int boom(int *p) {
    return *p;
}

int main(void) {
    printf("%f\\n", sqrt(4.0));
    fflush(stdout);
    return boom(0);
}
"""

ENDLESS: str = """
#include <signal.h>

int main(void) {
    signal(SIGTERM, SIG_IGN);
    signal(SIGHUP, SIG_IGN);
    volatile long n = 0;
    while (1) {
        n++;
    }
}
"""



class Cpp(DebuggerCase):
    plugins  = ["cpp_debugger", "debugger"]
    requires = [GDB, COMPILER]

    def test_debugging(self):
        self.open("sp ace/it's.cpp", SOURCE)
        self.toggle(ADDING, "return total")
        self.change(ADDING, hit_condition = ">= 2")
        self.act("start")
        self.assertEqual(self.status, "Building...")

        self.wait_until_stopped(ADDING)
        self.assertEqual(self.status, "Stopped at a breakpoint")
        self.assertEqual( self.get_frames(), ["add", "main"] )
        self.assertEqual( self.get_value("total"), "2" )
        self.assertIn( "total = 2", self.get_inline_values()[ self.find_line(ADDING) ] )

        self.assertEqual( self.evaluate("total * 2"), "4" )
        self.assertIn( "No symbol", self.evaluate("nope") )
        self.set_value("total", "0")
        self.assertEqual( self.get_value("total"), "0" )

        self.toggle(ADDING)
        self.resume("return total")
        self.assertEqual( self.get_value("total"), "5" )
        self.go("step_out", "int result")

        self.act("start")
        self.wait_for_console("name?")
        self.answer("ann")
        self.wait_until_ended()
        self.assertIn( "hello ann", self.get_console() )
        self.assertEqual(self.status, "Ended with exit code 3")
        self.assert_no_processes("gdb -q")

    def test_values(self):
        self.open("main.cpp", SOURCE)
        self.toggle("std::cout << \"name?")
        self.start("std::cout << \"name?")
        self.assertEqual( self.get_value("result"), "7" )
        self.expand("point")
        self.assertEqual( self.get_inside("point"), { "x": "1", "y": "2.5" } )

        self.change('std::cout << "name?', condition = "result == 1")
        self.toggle(ADDING)
        self.stop()
        self.start(ADDING)
        if not self.get_value("items"): self.expand("Arguments")
        self.expand("items")
        self.assertEqual( list( self.get_inside("items").values() ), ["1", "2", "3"] )

    def test_crash(self):
        self.open("crash.c", CRASH)
        self.start("return *p")
        self.assertIn("Segmentation fault", self.status)
        self.assertIn( "2.000000", self.get_console() )
        self.finish()
        self.assertIn("Crashed", self.status)

    def test_endless_program(self):
        self.open("endless.c", ENDLESS)
        self.act("start")
        self.wait_until_running()
        self.app.wait(500)
        self.go("pause")
        self.act("start")
        self.wait_until_running()
        self.debugger.shut_down()
        self.assert_no_processes("endless.c-")
        self.assert_no_processes("gdb -q")

    def test_what_can_not_be_started(self):
        self.open("bad.c", "int main(void) { retrn 0; }\n")
        self.act("start")
        self.assert_soon(lambda: self.status, "The build command failed with exit code 1")
        self.assertIn( "retrn", self.get_console() )

        self.open("head.hpp", "#pragma once\n")
        self.act("start")
        self.assertIn("Headers can't be run", self.status)

        self.add_configuration(adapter = "cpp", program = "head.hpp")
        with mock.patch.dict( os.environ, { "PATH": "/nope" } ):
            self.act("start")
            self.app.wait(100)

        self.assertIn("gdb is missing", self.status)
