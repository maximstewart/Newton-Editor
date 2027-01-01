# Python imports
import time

from dataclasses import dataclass, field

# Lib imports

# Application imports
from .spot import Spot



@dataclass
class CompletionRequest:
    """ What a server was asked to complete, and how that went. """
    id: int             = -1
    file: any           = None
    spot: Spot          = None
    is_answered: bool   = False
    # Note: The server left some out, and wants to be asked again as more is typed.
    is_incomplete: bool = False
    asked_at: float     = field(default_factory = time.monotonic)

    def covers(self, spot: Spot) -> bool:
        """ Its answer has all there is for the spot, or will have. """
        if not self.fits(spot): return False

        return not self.is_incomplete or spot.prefix == self.spot.prefix

    def fits(self, spot: Spot) -> bool:
        """ It's the same word, with maybe more of it typed. """
        return self.spot.is_same_word(spot) and spot.prefix.startswith(self.spot.prefix)
