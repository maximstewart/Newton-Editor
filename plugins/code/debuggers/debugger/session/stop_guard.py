# Python imports

# Lib imports

# Application imports



class StopGuard:
    """ Answers that are about an earlier stop of the program are of no use. """

    def __init__(self):
        super(StopGuard, self).__init__()

        self.count: int = 0


    def advance(self):
        self.count += 1

    def wrap(self, on_body: callable) -> callable:
        """
            Drops the answer if the program has gone on by then. The body only
            has an 'error' if it failed.
        """
        count = self.count

        def on_response(body: dict, error: str):
            if not count == self.count: return
            on_body({ "error": error } if error else body)

        return on_response
