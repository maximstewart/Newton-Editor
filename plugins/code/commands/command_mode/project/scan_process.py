# Python imports
import json
import os
import subprocess
import sys

# Lib imports

# Application imports
# Note: This runs on its own, so our packages aren't found otherwise.
sys.path.insert( 0, os.path.dirname( os.path.dirname( os.path.abspath(__file__) ) ) )

from substitution import Substitution



MAX_SIZE: int = 20 * 1024 * 1024



def send(message: dict):
    print( json.dumps(message), flush = True )

def list_files(root: str, globs: list[str]) -> list[bytes]:
    options = [ part for glob in globs for part in ("--glob", glob) ]
    result  = subprocess.run(
        [ "rg", "--no-config", "--files", "--null", *options, "./" ],
        cwd            = root,
        stdin          = subprocess.DEVNULL,
        capture_output = True
    )

    # Note: It also fails if there are no files, or if it can't read some folders.
    if not result.stdout and result.stderr:
        raise ValueError( result.stderr.decode(errors = "replace").strip().split("\n")[0] )

    return sorted(
        path.removeprefix(b"./") for path in result.stdout.split(b"\0") if path
    )

def read(path: bytes) -> str:
    """ Returns None if it isn't a text. Raises UnicodeDecodeError if we can't read it. """
    if os.path.getsize(path) > MAX_SIZE: raise OSError("Too big")

    with open(path, "rb") as file:
        data = file.read()

    return None if b"\0" in data else data.decode()

def scan(root: str, globs: list[str], text: str, opened: dict[str, str]):
    """ 'opened' has the text of files as they are in the editor. """
    substitution = Substitution(text)
    skipped      = 0

    for relative in list_files(root, globs):
        full = os.path.join( os.fsencode(root), relative )
        path = os.fsdecode(full)

        try:
            text = opened[path] if path in opened else read(full)
        except (OSError, UnicodeDecodeError):
            skipped += 1
            continue

        changes = substitution.find(text) if text else []
        if not changes: continue

        send({
            "path":    path,
            "text":    text,
            "changes": [ [item.line, item.start, item.text, item.edits] for item in changes ]
        })

    send({ "skipped": skipped })


if __name__ == "__main__":
    try:
        scan( **json.load(sys.stdin) )
    except FileNotFoundError:
        send({ "error": "Needs ripgrep (rg), which isn't installed" })
    except ValueError as e:
        send({ "error": str(e) })
