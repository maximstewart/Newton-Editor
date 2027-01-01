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
    """
    name: str
    purpose: str
    arch: str
    debian: str
    programs: tuple[str, ...] = ()
    check: str                = ""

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
NEOVIM      = _program("nvim", "comparing commands with the real ones", "neovim", "neovim")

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
    )
]



def find_missing(requirements: list[Requirement]) -> list[Requirement]:
    return [ requirement for requirement in requirements if not requirement.is_met() ]

def get_hint(missing: list[Requirement]) -> str:
    """ How to install them here, or on each system we know if this isn't one of those. """
    system = _find_system()
    lines  = [ f"  {item.name}, for {item.purpose}" for item in missing ]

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
