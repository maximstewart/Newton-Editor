# Python imports

# Lib imports

# Application imports



METHOD_NOT_FOUND: int = -32601



class ServerRequests:
    """ Answers what servers ask of us. They may wait on it, so all get a reply. """

    def __init__(self, fixes):
        super(ServerRequests, self).__init__()

        self._fixes = fixes


    def handle(self, session, request):
        params = request.params or {}

        match request.method:
            case "client/registerCapability":
                self._register(session, params)
                session.reply(request.id)
            case "client/unregisterCapability":
                self._unregister(session, params)
                session.reply(request.id)
            case "workspace/applyEdit":
                session.reply( request.id, self._apply_edit(session, params) )
            case "workspace/configuration":
                # Note: One answer per item, where None means to use the default.
                session.reply( request.id, [ None for _ in params.get("items", []) ] )
            case "window/workDoneProgress/create" | "window/showMessageRequest":
                session.reply(request.id)
            case _:
                logger.debug(f"LSP request '{request.method}' isn't supported...")
                session.reply_error(
                    request.id, METHOD_NOT_FOUND, f"Unsupported: {request.method}"
                )

    def _register(self, session, params: dict):
        for registration in params.get("registrations", []):
            session.registered.add( registration.get("method") )

            if not registration.get("method") == "workspace/executeCommand": continue
            options = registration.get("registerOptions") or {}
            session.commands.update( options.get("commands", []) )

    def _unregister(self, session, params: dict):
        # Note: The misspelling is the LSP's.
        for registration in params.get("unregisterations", []):
            session.registered.discard( registration.get("method") )

    def _apply_edit(self, session, params: dict) -> dict:
        reason = self._fixes.apply_server_edit( session, params.get("edit") or {} )
        if not reason: return { "applied": True }

        return { "applied": False, "failureReason": reason }
