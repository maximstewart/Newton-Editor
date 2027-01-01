# Python imports
import sys
import time

from unittest import mock

# Lib imports

# Application imports
from ..harness.language_server import CLOSED, LanguageServer
from .messages import ERROR, get_diagnostic, get_error
from .partagaz_case import PartagazCase



LOST: tuple = (
    "python", "Error",
    "Language server stopped: the connection to it was lost, check if Newton-LSP still runs"
)



class Connection(PartagazCase):
    def start(self, port: int = None):
        page = self.set_up_page("python", self.folder)
        if port: page.port_bttn.set_value(port)
        page.start_bttn.clicked()

    def stop(self):
        self.tabs.get_page("python").stop_bttn.clicked()
        self.wait_for_state("python", "Stopped")
        self.clear_log()

    def get_free_port(self) -> int:
        server = LanguageServer()
        server.stop()

        return server.port

    def start_late_server(self, port: int) -> LanguageServer:
        server = LanguageServer(port)
        self.addCleanup(server.stop)

        return server


    def test_log(self):
        self.stop()
        self.start()
        self.wait_for_state("python", "Ready")
        self.assert_logged(
            ( "python", "Info", f"Client is connecting to 127.0.0.1:{self.server.port}" ),
            ( "python", "Info", "Client is ready" )
        )

        self.clear_log()
        self.server.messages.clear()
        self.tabs.get_page("python").stop_bttn.clicked()
        self.assert_logged( ("python", "Info", "Client is closed") )
        self.assert_soon( self.server.get_methods, ["shutdown", "exit", CLOSED] )

    def test_losing_it(self):
        self.start_client("java", self.folder)

        for drop in [ self.server.drop_connection, self.server.close_connection ]:
            with self.subTest(drop = drop.__name__):
                self.start_client("python", self.folder)
                self.report( get_diagnostic(ERROR, 0, 0, "bad") )
                self.clear_log()
                count = self.server.connection_count

                drop("python")
                self.wait_for_state("python", "Failed")
                self.assert_logged(LOST)
                self.expect_error("lost")

                self.app.wait(500)
                self.assertEqual( self.server.connection_count, count, "It shouldn't retry" )
                self.assertEqual( self.get_findings(), [] )
                self.assertEqual(self.get_state("java"), "Ready")
                self.assertFalse( self.panel.is_visible() )

    def test_losing_it_early(self):
        self.stop()
        self.server.muted.add("initialize")
        self.start()
        self.wait_for_state("python", "Starting")
        self.clear_log()
        self.server.drop_connection("python")
        self.assert_logged(LOST)
        self.expect_error("lost")

    def test_losing_it_while_stopping(self):
        self.server.muted.add("shutdown")
        self.tabs.get_page("python").stop_bttn.clicked()
        self.wait_for_state("python", "Stopping")
        self.app.wait(100)
        self.server.drop_connection("python")
        self.assert_logged( ("python", "Info", "Client is closed") )

    def test_server_stops(self):
        """ Newton-LSP tells so if the language server behind it ends. """
        self.server.send( "python", {
            "type": "server-stopped", "lang_id": "python", "message": "exited with code 1"
        } )
        self.assert_logged(
            ("python", "Error", "Language server stopped: exited with code 1")
        )
        self.expect_error("exited with code 1")
        self.assertTrue( self.tabs.get_page("python").start_bttn.get_visible() )

    def test_server_that_starts_late(self):
        self.stop()
        port   = self.get_free_port()
        self.start(port)
        self.app.wait(700)
        server = self.start_late_server(port)
        self.wait_for_state("python", "Ready")
        self.assertEqual(server.connection_count, 1)

    def test_stopping_while_it_connects(self):
        self.stop()
        port   = self.get_free_port()
        self.start(port)
        self.app.wait(200)
        self.tabs.get_page("python").stop_bttn.clicked()
        server = self.start_late_server(port)
        self.app.wait(1200)
        self.assertEqual(server.connection_count, 0)

    def test_server_that_refuses(self):
        self.stop()
        self.server.errors["initialize"] = get_error("bad root")
        self.start()
        self.wait_for_state("python", "Failed")
        self.assertEqual(
            self.get_log()[-1], ("python", "Error", "Language server stopped: bad root")
        )
        self.expect_error("bad root")

    def test_server_that_never_gets_ready(self):
        self.stop()
        self.server.muted.add("initialize")

        with mock.patch.object(
            sys.modules["lsp_manager.session.session"], "INITIALIZE_TIMEOUT", 500
        ):
            self.start()
            self.wait_for_state("python", "Failed")

        self.app.errors.messages.clear()
        self.server.muted.clear()
        self.start()
        self.wait_for_state("python", "Ready")
        self.app.wait(700)
        self.assertEqual(self.get_state("python"), "Ready")

    def test_requests_of_the_server(self):
        session = self.manager.sessions.get("python")
        replies = [
            ( "client/registerCapability", { "registrations": [ {
                "id": "1", "method": "workspace/executeCommand",
                "registerOptions": { "commands": ["later"] }
            } ] }, None ),
            ( "workspace/configuration",        { "items": [ {}, {} ] }, [None, None] ),
            ( "window/workDoneProgress/create", { "token": 1 },          None )
        ]

        for method, params, result in replies:
            request_id = self.server.ask("python", method, params)
            self.app.wait_for(lambda: request_id in self.server.replies, method)
            self.assertEqual( self.server.replies[request_id]["result"], result )

        self.assertTrue( session.can_run("later") )
        self.assertFalse( session.can_run("other") )

        request_id = self.server.ask("python", "what/ever", None)
        self.app.wait_for(lambda: request_id in self.server.replies, "the error")
        self.assertEqual( self.server.replies[request_id]["error"]["code"], -32601 )



class Quitting(PartagazCase):
    """ Servers get told if Newton is closed, but they can't keep it from closing. """

    def setUp(self):
        super(Quitting, self).setUp()

        self.start_client("java", self.folder)
        self.server.messages.clear()

    def quit(self) -> float:
        """ Returns how long it took, in seconds. """
        import core.window

        start = time.monotonic()
        with mock.patch.object(core.window.Gtk, "main_quit") as main_quit:
            self.app.window.stop()

        # Note: So that the next test can do so again.
        self.app.window._is_stopping = False
        main_quit.assert_called_once()

        return time.monotonic() - start


    def test_all_are_closed(self):
        self.assertLess(self.quit(), 1)
        for language in ("python", "java"):
            self.assert_soon(
                lambda: self.server.get_methods(language), ["shutdown", "exit", CLOSED]
            )

    def test_servers_that_do_not_answer(self):
        self.server.muted.add("shutdown")
        self.assertLess(self.quit(), 5)
        self.assertEqual(self.manager.sessions.get_all(), [])

    def test_failing(self):
        with mock.patch.object(
            self.manager.sessions, "close_all_and_wait", side_effect = RuntimeError("boom")
        ):
            self.assertLess(self.quit(), 1)

        self.app.errors.messages.clear()
