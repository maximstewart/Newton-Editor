# Python imports
import argparse
import os
import time

from concurrent.futures import ThreadPoolExecutor

# Lib imports

# Application imports
from .home import ROOT
from .module_run import ModuleRun, Report
from .requirements import BROADWAY, NEWTON, XEPHYR, find_missing, get_hint



TESTS        = ROOT / "tests"
# Note: The folder of those with real language servers.
SERVERS: str = "real_servers"



def main() -> int:
    args    = _parse_args()
    modules = _find_modules(args)

    if args.list:
        print( "\n".join(modules) )
        if not args.all: print(f"\nOnly if asked for, as they're slow: {SERVERS}")
        return 0

    if not modules:
        print("No tests match. 'python3 tests --list' shows all there are")
        return 1

    missing = find_missing([ *NEWTON, XEPHYR if args.show else BROADWAY ])
    if missing:
        print( f"The tests need:\n{get_hint(missing)}" )
        return 1

    start = time.monotonic()
    runs  = [ ModuleRun(module, args) for module in modules ]
    jobs  = 1 if args.show else args.jobs

    with ThreadPoolExecutor(max_workers = jobs) as executor:
        try:
            reports = list( executor.map(lambda run: _run(run, args), runs) )
        except KeyboardInterrupt:
            for run in runs: run.stop()
            print("Stopped")
            return 130

    _print_summary( reports, time.monotonic() - start )
    return int( any(report.failed for report in reports) )

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog = "python3 tests", description = "Runs the tests in a Newton of their own."
    )

    add = parser.add_argument
    add(
        "names", nargs = "*",
        help = "only modules with one of these in their name, such as command_mode"
    )
    add(
        "-k", action = "append", default = [], metavar = "TEST",
        help = "only tests with this in their name"
    )
    add(
        "-a", "--all", action = "store_true",
        help = f"also run those with real language servers, same as naming '{SERVERS}'"
    )
    add("-l", "--list", action = "store_true", help = "list the modules")
    add(
        "-s", "--show", action = "store_true",
        help = "show Newton in a window, one module at a time"
    )
    add(
        "-p", "--pause", type = int, default = 400, metavar = "MS",
        help = "how long to wait after each step with --show (%(default)s)"
    )
    add(
        "-j", "--jobs", type = int, default = _get_jobs(),
        help = "how many modules to run at the same time (%(default)s)"
    )
    add(
        "-v", "--verbose", action = "store_true",
        help = "print all output, also of tests that pass"
    )
    add(
        "--keep", action = "store_true",
        help = "keep the home folders, to look at the files in them"
    )

    return parser.parse_args()

def _get_jobs() -> int:
    return max( 1, min(4, (os.cpu_count() or 2) // 2) )

def _find_modules(args: argparse.Namespace) -> list[str]:
    names   = args.names
    is_all  = args.all or any( name.startswith(SERVERS) for name in names )
    modules = [
        ".".join( path.relative_to(TESTS).with_suffix("").parts )
        for path in sorted( TESTS.rglob("test_*.py") )
    ]

    return [
        module for module in modules
        if ( is_all or not module.startswith(f"{SERVERS}.") )
        and ( not names or any(name in module for name in names) )
    ]

def _run(run: ModuleRun, args: argparse.Namespace) -> Report:
    report = run.run()
    if not run.is_stopped: _print_report(report, args)

    return report

def _print_report(report: Report, args: argparse.Namespace):
    state = "FAILED" if report.failed else "ok" if report.count or not report.skipped else "skipped"
    lines = [ f"{state:<7} {report.module:<34} {report.count:>3} tests  {report.seconds:>5.1f} s" ]

    if report.home:  lines.append(f"  Home: {report.home}")
    if args.verbose: lines.append(report.log)

    print( "\n".join(lines), flush = True )

def _print_summary(reports: list[Report], seconds: float):
    count  = sum(report.count for report in reports)
    failed = [ (report.module, *item) for report in reports for item in report.failed ]
    hints  = {}

    for report in reports:
        for name, reason in report.skipped:
            hints.setdefault(reason, []).append(f"{report.module}: {name}")

    for reason, names in hints.items():
        print( "\nSkipped " + ", ".join(names) + f"\n  {reason.strip()}" )

    for module, name, trace in failed:
        print( f"\nFAILED {module}: {name}\n{trace}" )

    skipped = sum( len(report.skipped) for report in reports )
    print( f"\n{count} tests, {len(failed)} failed, {skipped} skipped, {seconds:.0f} s" )
