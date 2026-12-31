# Python imports

# Lib imports

# Application imports



def is_address(path: str) -> bool:
    """ Code of libraries has one instead of a path, which only the server knows. """
    return "://" in path

def get_identity(address: str) -> str:
    """ The rest is about how it was found, such as through which project. """
    return address.partition("?")[0]
