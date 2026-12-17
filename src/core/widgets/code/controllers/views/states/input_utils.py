# Python imports

# Lib imports
import gi
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk

# Application imports



def get_printable_char(eve, key_mapper) -> str | None:
    if key_mapper.is_control(eve) or key_mapper.is_super(eve):
        return None

    _, _, is_alt = key_mapper.get_modkeys_states(eve)
    if is_alt: return None

    unicode_value = Gdk.keyval_to_unicode(eve.keyval)
    if not unicode_value: return None

    char = chr(unicode_value)
    if not char.isprintable(): return None

    return char
