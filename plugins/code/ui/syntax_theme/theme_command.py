# Python imports

# Lib imports

# Application imports
from .themes import Themes



ON: str  = "on"
OFF: str = "off"



class ThemeCommand:
    """ Shows or sets the theme in command mode, and turns it on or off. """

    def __init__(self, themes: Themes):
        super(ThemeCommand, self).__init__()

        self.name: str             = "theme"
        self.help: str             = "Sets the colors of code: theme dracula. off goes back to " \
                                     "Newton's own, and on to the last one"

        self._themes: Themes       = themes
        self._set_theme: callable  = None
        self._set_on: callable     = None


    def set_callbacks(self, set_theme: callable, set_on: callable):
        self._set_theme = set_theme
        self._set_on    = set_on

    def get_values(self) -> list[tuple[str, str]]:
        switch = (OFF, "Newton's own style") if self._themes.is_on \
                 else (ON, f"Back to {self._themes.picked.name}")

        return [ *[ (theme.theme_id, theme.name) for theme in self._themes.get_all() ], switch ]

    def run(self, request):
        text = request.args.strip().lower()
        if not text:
            self._show(request, "It's")
            return

        if text in [ON, OFF]:
            self._set_on(text == ON)
            self._show(request, "It's now")
            return

        theme = self._themes.find(request.args)
        if not theme:
            request.fail(f"Unknown theme: {request.args}. The popup lists them after 'theme '")
            return

        self._set_theme(theme)
        self._show(request, "It's now")

    def _show(self, request, start: str):
        name = self._themes.picked.theme_id
        request.show(
            f"{start} {name}" if self._themes.is_on else f"{start} off. 'theme on' goes back to {name}"
        )
