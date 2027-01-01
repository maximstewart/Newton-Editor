# Python imports
import subprocess

from pathlib import Path

# Lib imports

# Application imports



def compile_program(source: Path) -> Path:
    """ Returns the program, which is next to its source. """
    program = source.with_suffix("")
    subprocess.run([ "g++", "-g", "-O0", str(source), "-o", str(program) ], check = True)

    return program
