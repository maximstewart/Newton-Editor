"""
    Passes what it's given on to the debug server, and back. Its text gets run with
    Python where the server is, so it can't import anything of ours.
"""

# Python imports
import json
import os
import socket
import sys
import threading

# Lib imports

# Application imports



END_TIMEOUT = 5



def end_session(connection):
    """
        We only stop hearing from Newton if it's gone, which the program would outlive.
        One that ran before it has to go on, though.
    """
    data = json.dumps({
        "seq":       1000000,
        "type":      "request",
        "command":   "disconnect",
        "arguments": { "terminateDebuggee": sys.argv[2] == "terminate" }
    }).encode()

    try:
        connection.sendall( f"Content-Length: {len(data)}\r\n\r\n".encode() + data )
    except OSError:
        ...

    threading.Timer(END_TIMEOUT, os._exit, [0]).start()

def send_input(connection):
    while data := os.read(0, 65536):
        connection.sendall(data)

    end_session(connection)

def main():
    connection = socket.create_connection( ("127.0.0.1", int( sys.argv[1] )) )
    threading.Thread(target = send_input, args = [connection], daemon = True).start()

    while data := connection.recv(65536):
        try:
            os.write(1, data)
        except OSError:
            # Note: Nobody is listening anymore, but the program still has to end.
            ...

    os._exit(0)



main()
