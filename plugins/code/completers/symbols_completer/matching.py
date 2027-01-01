# Python imports

# Lib imports

# Application imports



def has_in_order(text: str, letters: str) -> bool:
    """ Such as 'npe' in 'nullpointerexception'. """
    rest = iter(text)
    return all( letter in rest for letter in letters )

def get_matches(entries: list[dict], prefix: str) -> tuple[list[dict], list[dict]]:
    """ Those that start with it, and those that just have its letters. """
    prefix = prefix.casefold()
    first  = []
    others = []

    for entry in entries:
        text = entry["text"].casefold()

        if text.startswith(prefix):
            first.append(entry)
        elif has_in_order(text, prefix):
            others.append(entry)

    return first, others
