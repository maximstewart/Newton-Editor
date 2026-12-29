# Python imports

# Lib imports

# Application imports
from .finding import Finding



class Findings:
    """ Holds the findings of every source by file. """

    def __init__(self):
        super(Findings, self).__init__()

        self._findings: dict[tuple[str, str], list[Finding]] = {}


    def update(self, source: str, uri: str, diagnostics: list[dict]):
        self._findings.pop( (source, uri), None )
        if not diagnostics: return

        self._findings[ (source, uri) ] = [
            Finding(source, uri, diagnostic) for diagnostic in diagnostics
        ]

    def get_sorted(self) -> list[Finding]:
        """ Most severe first, then by file and position. """
        return sorted(
            [ finding for findings in self._findings.values() for finding in findings ],
            key = lambda finding: (finding.severity, finding.fpath, finding.start)
        )
