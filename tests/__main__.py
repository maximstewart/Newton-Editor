# Python imports
import sys

from pathlib import Path

# Lib imports

# Application imports
# Note: Lets 'python3 tests' work from any folder.
sys.path[0] = str( Path(__file__).resolve().parent.parent )
sys.dont_write_bytecode = True

from tests.harness.runner import main



if __name__ == "__main__":
    sys.exit( main() )
