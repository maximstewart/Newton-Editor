# Python imports
import re
from pathlib import Path

# Lib imports

# Application imports



MAIN_CLASS: str     = "org.junit.platform.console.ConsoleLauncher"
JAR: str            = "junit-platform-console-standalone"
# Note: The only ones to stop at, as JUnit has others itself while it starts.
EXCEPTIONS: list    = ["java.lang.AssertionError"]

# Note: The packages of JUnit 4 and later, and of JUnit 3.
IMPORT: re.Pattern  = re.compile(r"^\s*import\s+(static\s+)?(org\.junit|junit)\.", re.MULTILINE)



def has_tests(text: str) -> bool:
    return bool( IMPORT.search(text) )

def find_jar(bundles: list[str]) -> str:
    """ Returns the latest one that's next to one of these jars, or an empty text. """
    folders = { Path(bundle).parent for bundle in bundles }
    jars    = [ jar for folder in folders for jar in folder.glob(f"{JAR}-*.jar") ]

    return str( max(jars, key = get_version) ) if jars else ""

def get_version(jar: Path) -> list[int]:
    return [ int(number) for number in re.findall(r"\d+", jar.stem) ]

def get_arguments(class_name: str, method: str) -> list[str]:
    """ Without a method, all of the class is run. """
    arguments = [ "execute", "--disable-banner", "--select-class", class_name ]
    if not method: return arguments

    # Note: It's a pattern, in which these have a meaning of their own.
    name = f"{class_name}#{method}".replace(".", "[.]").replace("$", "[$]")
    return [ *arguments, "--include-methodname", f"^{name}$" ]
