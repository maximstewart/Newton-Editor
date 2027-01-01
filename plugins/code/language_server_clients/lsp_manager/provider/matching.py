# Python imports

# Lib imports

# Application imports



def has_in_order(text: str, letters: str) -> bool:
    """ Such as 'npe' in 'nullpointerexception'. """
    rest = iter(text)
    return all( letter in rest for letter in letters )

def get_matches(entries: list[dict], prefix: str) -> list[dict]:
    """ First those that start with it, each in the order that they come in. """
    prefix = prefix.casefold()
    first  = []
    others = []

    for entry in entries:
        text = ( entry.get("filter") or entry["label"] ).casefold()

        if text.startswith(prefix):
            first.append(entry)
        elif has_in_order(text, prefix):
            others.append(entry)

    return first + others
