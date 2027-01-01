# Python imports
import re

# Lib imports

# Application imports



def get_companions(completion) -> list:
    """ Providers that want to be shown along with the LSP's, such as the project's symbols. """
    return [
        provider for provider in completion.get_providers()
        if getattr(provider, "is_shown_with_lsp", False)
    ]

def leave_out_listed(context, entries: list[dict]) -> list[dict]:
    """ Those that companions list already. """
    names = set()
    for provider in get_companions( context.get_property("completion") ):
        names |= provider.get_names(context)

    return [ entry for entry in entries if not _get_name( entry["text"] ) in names ] \
        if names else entries

def _get_name(text: str) -> str:
    """ Without what some servers insert after it, such as '()'. """
    found = re.match(r"\w+", text)
    return found[0] if found else text
