# Python imports
import json
import shutil
import tempfile

from pathlib import Path

# Lib imports

# Application imports



ROOT: Path              = Path(__file__).resolve().parent.parent.parent
CONFIG: Path            = ROOT / "user_config" / "usr" / "share" / "newton"
# Note: Newton looks for it by another name than the one it has in there.
RENAMED: dict[str, str] = { "contexct_menu.json": "context_menu.json" }



class Home:
    """
        A home folder for Newton with the plugins from here, so that tests never touch
        the user's settings. No plugin loads by itself, as tests load what they need.
    """

    def __init__(self):
        super(Home, self).__init__()

        self.path: Path    = Path( tempfile.mkdtemp(prefix = "newton-tests-") )
        self.config: Path  = self.path / ".config" / "newton"
        self.plugins: Path = self.config / "plugins"

        shutil.copytree(CONFIG, self.config)
        for name, new_name in RENAMED.items():
            if (self.config / name).exists(): (self.config / name).rename(self.config / new_name)

        for manifest in (ROOT / "plugins" / "code").rglob("manifest.json"):
            self._copy_plugin(manifest.parent)


    def remove(self):
        shutil.rmtree(self.path, ignore_errors = True)

    def _copy_plugin(self, folder: Path):
        target   = self.plugins / folder.name
        manifest = target / "manifest.json"

        shutil.copytree( folder, target, ignore = shutil.ignore_patterns("__pycache__") )

        data             = json.loads( manifest.read_text() )
        data["autoload"] = False
        manifest.write_text( json.dumps(data) )
