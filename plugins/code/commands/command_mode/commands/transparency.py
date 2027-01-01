# Python imports

# Lib imports

# Application imports
from ..dto import ModeRequest



SOLID: int = 100



class Transparency:
    """ Sets how solid the window's background is. It's saved with the other settings. """

    def run(self, request: ModeRequest):
        theming = settings_manager.settings.theming
        if not request.args:
            request.show(
                f"It's {theming.transparency}, from 0 for see-through to {SOLID} for solid"
            )
            return

        value = request.args.removesuffix("%")
        if not value.isascii() or not value.isdecimal() or int(value) > SOLID:
            request.fail(f"It has to be a number from 0 to {SOLID}, such as: transparency 80")
            return

        # Note: What gets removed goes by the setting, so it has to be done first.
        event_system.emit("remove-transparency")
        theming.transparency = int(value)
        event_system.emit("update-transparency")
