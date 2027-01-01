# Python imports
import shutil
import subprocess
import sys

from dataclasses import dataclass
from pathlib import Path

# Lib imports

# Application imports



INSTALL: dict[str, str] = {
    "arch":   "sudo pacman -S --needed",
    "debian": "sudo apt install",
    "ubuntu": "sudo apt install"
}
PLUGIN: Path            = \
    Path(__file__).resolve().parents[2] / "plugins" / "code" / "event-watchers" / "tree_sitter"
# Note: These aren't in git, and have to be for the Python that's used.
TREE_SITTER_CHECK: str  = """
import ctypes, sys
sys.path.insert(0, "{0}/libs")
import tree_sitter
ctypes.CDLL("{0}/languages/languages.so")
"""
# Note: The variable that has the user's own home folder, as tests get another.
USER_HOME: str          = "NEWTON_TESTS_USER_HOME"
BUNDLES: str            = ".config/lsps/jdtls/bundles"
IMAGE: str              = "newton-lsp"
IMAGE_CHECK: str        = f"""
import os, subprocess
environment = {{ **os.environ, "HOME": os.environ["{USER_HOME}"] }}
subprocess.run(["podman", "image", "exists", "{IMAGE}"], env = environment, check = True)
"""
BUNDLES_CHECK: str      = f"""
import os, pathlib
folder = pathlib.Path(os.environ["{USER_HOME}"]) / "{BUNDLES}"
for name in ["com.microsoft.java.debug.plugin-*.jar", "junit-platform-console-standalone-*.jar"]:
    next( folder.glob(name) )
"""
GODOT_CHECK: str        = """
import os, shutil
assert shutil.which( os.environ.get("GODOT", "godot") )
"""
LABELS: dict[str, str]  = { "arch": "Arch", "debian": "Debian", "ubuntu": "Ubuntu" }



@dataclass(frozen = True)
class Requirement:
    """
        Something a test needs that may not be installed.
        name:     The program, or what it's for.
        purpose:  What the tests use it for.
        arch:     The package that has it on Arch.
        debian:   Same, for Debian and Ubuntu.
        programs: Any one of these will do.
        check:    Python code that fails without it, if it isn't a program.
        how:      How to get it, if no package has it.
    """
    name: str
    purpose: str
    arch: str
    debian: str
    programs: tuple[str, ...] = ()
    check: str                = ""
    how: str                  = ""

    def is_met(self) -> bool:
        if self.check:
            result = subprocess.run([ sys.executable, "-c", self.check ], capture_output = True)
            return result.returncode == 0

        return any( shutil.which(program) for program in self.programs )



def _program(name: str, purpose: str, arch: str, debian: str) -> Requirement:
    return Requirement(name, purpose, arch, debian, programs = (name,))

def _library(name: str, purpose: str, packages: tuple[str, str], check: str) -> Requirement:
    return Requirement(name, purpose, *packages, check = check)

def _gir(name: str, version: str, packages: tuple[str, str]) -> Requirement:
    check = f"import gi; gi.require_version('{name}', '{version}')"
    return _library(f"{name} {version}", "Newton", packages, check)



BROADWAY    = _program("broadwayd", "a hidden display", "gtk3", "libgtk-3-bin")
XEPHYR      = _program("Xephyr", "showing the tests", "xorg-server-xephyr", "xserver-xephyr")
X_SERVER    = Requirement(
    "Xvfb", "real keys on a hidden display", "xorg-server-xvfb", "xvfb",
    programs = ("Xvfb", "Xephyr")
)
OPENBOX     = _program("openbox", "giving windows the focus", "openbox", "openbox")
XDOTOOL     = _program("xdotool", "real keys and clicks", "xdotool", "xdotool")
RIPGREP     = _program("rg", "searching projects", "ripgrep", "ripgrep")
GIT         = _program("git", "listing changed files", "git", "git")
NEOVIM      = _program("nvim", "comparing commands with the real ones", "neovim", "neovim")
DEBUGPY     = _library(
    "debugpy", "debugging Python", ("python-debugpy", "python3-debugpy"), "import debugpy"
)
GDB         = _program("gdb", "debugging C and C++", "gdb", "gdb")
GDBSERVER   = _program("gdbserver", "attaching to programs", "gdb", "gdbserver")
COMPILER    = _program("g++", "compiling C and C++", "gcc", "g++")
PODMAN      = _program("podman", "running language servers", "podman", "podman")
NEWTON_LSP  = Requirement(
    "Newton-LSP", "its language servers", "", "", check = IMAGE_CHECK,
    how = f"Build Newton-LSP's image, and call it '{IMAGE}'"
)
JAVA_JARS   = Requirement(
    "the jars of java_debugger", "debugging Java", "", "", check = BUNDLES_CHECK,
    how = f"Put both jars that java_debugger's readme tells of into ~/{BUNDLES}"
)
GODOT       = Requirement(
    "Godot 4", "debugging GDScript", "", "", check = GODOT_CHECK,
    how = "Have it as 'godot', or set GODOT to its path"
)
TREE_SITTER = Requirement(
    "tree_sitter's compiled files", "folding, and coloring code", "", "",
    check = TREE_SITTER_CHECK.format(PLUGIN),
    how   = "Put the '_binding' of the tree-sitter package from pip into the plugin's "
            "libs/tree_sitter, and what languages/scripts/build.sh makes into languages"
)

NEWTON: list[Requirement] = [
    _library(
        "PyGObject", "Newton", ("python-gobject python-cairo", "python3-gi python3-gi-cairo"),
        "import gi, cairo"
    ),
    _gir("Gtk", "3.0", ("gtk3", "gir1.2-gtk-3.0")),
    _gir("GtkSource", "4", ("gtksourceview4", "gir1.2-gtksource-4")),
    _gir("Vte", "2.91", ("vte3", "gir1.2-vte-2.91")),
    _gir("WebKit2", "4.1", ("webkit2gtk-4.1", "gir1.2-webkit2-4.1")),
    _library(
        "setproctitle", "Newton", ("python-setproctitle", "python3-setproctitle"),
        "import setproctitle"
    ),
    _gir("AppIndicator3", "0.1", ("libappindicator", "gir1.2-appindicator3-0.1"))
]



def find_missing(requirements: list[Requirement]) -> list[Requirement]:
    return [ requirement for requirement in requirements if not requirement.is_met() ]

def get_hint(missing: list[Requirement]) -> str:
    """ How to install them here, or on each system we know if this isn't one of those. """
    system = _find_system()
    lines  = [ f"  {item.name}, for {item.purpose}" for item in missing ]

    lines   += [ f"  {item.how}" for item in missing if item.how ]
    missing  = [ item for item in missing if not item.how ]
    if not missing: return "\n".join(lines)

    for name in [ system ] if system else INSTALL:
        packages = " ".join( dict.fromkeys(
            item.arch if name == "arch" else item.debian for item in missing
        ) )
        lines.append(f"  {LABELS[name]}: {INSTALL[name]} {packages}")

    return "\n".join(lines)

def _find_system() -> str:
    """ Returns an empty text if we have no packages for it. """
    try:
        lines = Path("/etc/os-release").read_text().splitlines()
    except OSError:
        return ""

    release = dict( line.split("=", 1) for line in lines if "=" in line )
    # Note: Others are based on one that we know, such as Mint or Manjaro.
    names   = [ release.get("ID", ""), *release.get("ID_LIKE", "").strip('"').split() ]

    return next( (name.strip('"') for name in names if name.strip('"') in INSTALL), "" )
