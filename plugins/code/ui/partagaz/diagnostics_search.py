# Python imports
import os

# Lib imports

# Application imports
from .finding import SEVERITIES, Finding
from .findings import Findings



class DiagnosticsSearch:
    """ Lists what language servers found in Telescope, most severe first. """

    def __init__(self, findings: Findings):
        super(DiagnosticsSearch, self).__init__()

        self._findings: Findings = findings


    def search(self, request):
        request.add([
            self._to_item(finding, request.root)
            for finding in self._findings.get_sorted()
        ])
        request.finish()

    def stop(self):
        ...

    def _to_item(self, finding: Finding, root: str) -> dict:
        line, column = finding.start
        path         = finding.fpath
        label        = path
        message      = " ".join( finding.message.split() )

        if root and path.startswith(f"{root}{os.sep}"):
            label = os.path.relpath(path, root)

        label  = f"{label}:{line + 1}"
        detail = f"{SEVERITIES[finding.severity][0]}: {message}"

        return {
            "label":  label,
            "detail": detail,
            "filter": f"{detail} {label}",
            "path":   path,
            "line":   line,
            "column": column
        }
