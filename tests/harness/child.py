# Python imports
import json
import os
import sys
import unittest

# Lib imports
import gi
# Note: Set here, before any test imports them.
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GtkSource', '4')

# Application imports



def main(module: str, report_path: str, patterns: list[str]):
    """ Runs the tests of one module, in a process and a Newton of their own. """
    loader = unittest.TestLoader()
    if patterns:
        loader.testNamePatterns = [ f"*{pattern}*" for pattern in patterns ]

    suite  = loader.loadTestsFromName(module)
    result = unittest.TextTestRunner(stream = sys.stdout, verbosity = 2).run(suite)
    failed = [ *result.failures, *result.errors ]

    with open(report_path, "w") as file:
        json.dump({
            "count":   result.testsRun,
            "failed":  [ [str(test), trace] for test, trace in failed ],
            "skipped": [ [str(test), reason] for test, reason in result.skipped ]
        }, file)

    sys.stdout.flush()
    # Note: Leaves threads and widgets be, as all of it only lived for this.
    os._exit( bool(failed) )



if __name__ == "__main__":
    main( sys.argv[1], sys.argv[2], sys.argv[3:] )
