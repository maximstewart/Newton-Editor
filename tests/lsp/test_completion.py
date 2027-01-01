# Python imports

# Lib imports

# Application imports
from .completion_case import CANCEL, COMPLETION, CompletionCase
from .messages import get_error, get_range



class Asking(CompletionCase):
    """ When the server gets asked, and what it knows by then. """

    def get_contexts(self) -> list[dict]:
        return [ params["context"] for params in self.server.get_params(COMPLETION) ]

    def test_once_per_word(self):
        self.insert("va")
        self.assert_shown("value_1", "value_2")
        self.assertEqual( len( self.get_requests() ), 1 )
        self.assertEqual( self.server.documents[ self.path.as_uri() ], self.app.text )

        self.insert("lue_")
        self.assert_shown("value_1", "value_2")
        self.assertEqual( len( self.get_requests() ), 1 )

        self.insert(" + o")
        self.assert_shown("other")
        self.assertEqual( len( self.get_requests() ), 2 )

    def test_soon(self):
        self.insert("v")
        self.app.wait(250)
        self.assertEqual( self.get_shown(), ["value_1", "value_2"] )

    def test_trigger_characters(self):
        self.insert("a")
        self.assert_requests( (1, 1) )
        self.insert(".")
        self.assert_shown("other", "value_1", "value_2")
        self.assert_requests( (1, 1), (1, 2) )
        self.assertEqual( self.get_contexts(), [
            { "triggerKind": 1 }, { "triggerKind": 2, "triggerCharacter": "." }
        ] )

        self.insert("v")
        self.assert_shown("value_1", "value_2")
        self.assert_requests( (1, 1), (1, 2) )

    def test_trigger_characters_that_come_later(self):
        self.server.ask( "python", "client/registerCapability", { "registrations": [ {
            "id": "1", "method": COMPLETION, "registerOptions": { "triggerCharacters": ["@"] }
        } ] } )
        self.app.wait_for(lambda: self.server.replies, "the reply")
        self.insert("@")
        self.assert_requests( (1, 1) )

    def test_nothing_to_complete(self):
        for text in [" ", "\n", "12", "(", ")"]:
            self.insert(text)
            self.app.wait(100)

        self.assert_requests()
        self.assertEqual( self.get_shown(), [] )

    def test_changes_without_completion_are_sent_after_a_pause(self):
        self.insert("(")
        self.app.wait(300)
        self.assertEqual( self.server.get_methods(), [] )
        self.assert_soon( lambda: self.server.documents[ self.path.as_uri() ], self.app.text )

    def test_going_back(self):
        self.insert("val")
        self.assert_requests( (1, 3) )

        # Note: There can be more for less letters.
        buffer = self.app.buffer
        buffer.backspace( buffer.get_iter_at_mark( buffer.get_insert() ), True, True )
        self.assert_requests( (1, 3), (1, 2) )

    def test_incomplete_lists(self):
        self.tell("value_1", is_incomplete = True)
        self.insert("v")
        self.assert_shown("value_1")
        self.tell("value_1", "value_22")
        self.insert("a")
        self.assert_shown("value_1", "value_22")
        self.assert_requests( (1, 1), (1, 2) )

        self.insert("l")
        self.assert_requests( (1, 1), (1, 2) )

    def test_incomplete_list_while_typing_on(self):
        self.server.muted.add(COMPLETION)
        self.insert("v")
        self.assert_requests( (1, 1) )
        self.insert("a")
        self.assert_requests( (1, 1) )

        self.server.answer( COMPLETION, self.get_list("value_1", is_incomplete = True) )
        self.assert_requests( (1, 1), (1, 2) )
        self.assertEqual( self.get_contexts()[-1], { "triggerKind": 3 } )
        self.assertEqual( self.server.documents[ self.path.as_uri() ], self.app.text )

    def test_edit_that_changes_nothing(self):
        # Note: As when a file is loaded, which also signals inserts.
        self.app.set_cursor(0, 1)
        self.insert("b")
        self.app.buffer.undo()
        self.app.set_cursor(0, 1)
        self.app.wait(700)
        self.server.messages.clear()
        self.app.buffer.insert_at_cursor("b")
        self.app.buffer.undo()
        self.assertEqual(self.app.text, "a = 1\n\nb = 2\n")
        self.assert_requests()

    def test_loading(self):
        self.app.open( self.write("more.py", "value") )
        self.app.wait(700)
        self.assert_requests()

    def test_shortcut(self):
        self.app.view.command.exec("show_completion")
        self.assert_shown("other", "value_1", "value_2")
        self.assert_requests( (1, 0) )

        # Note: It gets a new one each time.
        self.tell("newer")
        self.app.view.command.exec("show_completion")
        self.assert_shown("newer")
        self.assert_requests( (1, 0), (1, 0) )

    def test_shortcut_without_a_server(self):
        self._stop_clients()
        self.app.view.command.exec("show_completion")
        self.app.wait(100)
        self.assertEqual( self.get_shown(), [] )



class Waiting(CompletionCase):
    """ There's only one request at a time. """

    def setUp(self):
        super(Waiting, self).setUp()
        self.server.muted.add(COMPLETION)

    def start(self):
        """ The second word is typed while the first one is waited for. """
        self.insert("v")
        self.assert_requests( (1, 1) )
        self.insert(" + o")
        self.assert_requests( (1, 1) )

    def test_next_word(self):
        self.start()
        self.insert("t")
        self.app.wait(100)
        # Note: Opening the file and the like don't count, as only requests have an id.
        self.assertEqual( self.server.get_params(CANCEL), [ { "id": 1 } ] )

        self.server.muted.clear()
        self.server.answer( COMPLETION, self.get_list("value_1") )
        self.assert_shown("other")
        self.assert_requests( (1, 1), (1, 6) )
        self.assertEqual( self.server.documents[ self.path.as_uri() ], self.app.text )

    def test_cancelled(self):
        self.start()
        self.server.muted.clear()
        self.server.answer( COMPLETION, error = get_error("cancelled", -32800) )
        self.assert_shown("other")
        self.assert_logged()

    def test_cancelling_only_completion(self):
        # Note: Newton's own modules can only be imported once it runs.
        from libs.event_factory import Event_Factory

        event = Event_Factory.create_event(
            "find_lsp_places",
            kind = "definition", file = self.app.file, on_done = lambda *result: None
        )
        self.manager.emit_to("lsp_manager", event)
        self.insert("v")
        self.assert_requests( (1, 1) )
        self.assertNotIn( CANCEL, self.server.get_methods() )

    def test_nothing_wanted_anymore(self):
        self.start()
        self.insert(" ")
        self.app.wait(100)
        self.server.answer( COMPLETION, self.get_list("value_1", "other") )
        self.assert_requests( (1, 1) )
        self.assertEqual( self.get_shown(), [] )

    def test_moved_away(self):
        self.insert("v")
        self.assert_requests( (1, 1) )
        self.app.set_cursor(0, 1)
        self.server.answer( COMPLETION, self.get_list("value_1", "a") )
        self.app.wait(200)
        self.assertEqual( self.get_shown(), [] )

    def test_other_file(self):
        self.insert("v")
        self.assert_requests( (1, 1) )
        self.app.open( self.write("more.py", "value") )
        self.app.wait(100)
        self.server.answer( COMPLETION, self.get_list("value_1") )
        self.app.wait(200)
        self.assertEqual( self.get_shown(), [] )

    def test_server_that_never_answers(self):
        self.start()
        completion                    = self.manager.sessions.get("python").completion
        completion._request.asked_at -= 10
        self.insert("t")
        self.assert_requests( (1, 1), (1, 6) )

        # Note: It's too late for this one.
        self.server.answer( COMPLETION, self.get_list("other_1"), index = 0 )
        self.app.wait(200)
        self.assertEqual( self.get_shown(), [] )
        self.server.answer( COMPLETION, self.get_list("other") )
        self.assert_shown("other")

    def test_shortcut_while_waiting(self):
        self.insert("v")
        self.assert_requests( (1, 1) )
        self.insert(" ")
        self.app.view.command.exec("show_completion")
        self.app.wait(100)
        self.server.muted.clear()
        self.server.answer( COMPLETION, self.get_list("value_1") )
        self.assert_shown("other", "value_1", "value_2")
        self.assert_requests( (1, 1), (1, 2) )

    def test_failing(self):
        self.server.muted.clear()
        self.server.errors[COMPLETION] = get_error("broke")
        self.insert("v")
        self.assert_requests( (1, 1) )
        self.insert("alue")
        self.assert_requests( (1, 1) )
        self.assert_logged( ("python", "Error", f"'{COMPLETION}' failed: broke") )
        self.expect_error("broke")

        self.server.errors.clear()
        self.insert(" o")
        self.assert_shown("other")

    def test_failing_quietly(self):
        self.insert("v")
        self.assert_requests( (1, 1) )
        self.server.muted.clear()
        self.server.answer( COMPLETION, error = get_error("modified", -32801) )
        self.app.wait(100)
        self.insert("a")
        self.assert_shown("value_1", "value_2")



class Lists(CompletionCase):
    """ What's shown of what the server told. """

    def test_narrowing_down(self):
        self.tell("value_1", "value_12", "Value_2", "my_value", "value_123")
        self.insert("v")
        self.assert_shown("Value_2", "value_1", "value_12", "value_123", "my_value")
        for letters, names in [
            ( "al",  ["Value_2", "value_1", "value_12", "value_123", "my_value"] ),
            ( "ue_", ["Value_2", "value_1", "value_12", "value_123"] ),
            ( "1",   ["value_1", "value_12", "value_123"] ),
            ( "2",   ["value_12", "value_123"] ),
            # Note: There's nothing left to complete.
            ( "3",   [] )
        ]:
            self.insert(letters)
            self.assert_shown(*names)

        self.assertEqual( len( self.get_requests() ), 1 )

    def test_letters_in_order(self):
        self.tell("IndexError", "NullPointerException", "npe_last")
        self.insert("npe")
        self.assert_shown("npe_last", "NullPointerException")

    def test_servers_order_and_names(self):
        self.server.answers[COMPLETION] = [
            { "label": "vb(int a) : void", "sortText": "2", "filterText": "vb" },
            { "label": "zz", "sortText": "1", "filterText": "va" },
            { "label": "va hidden", "sortText": "0", "filterText": "x" }
        ]
        self.insert("v")
        self.assert_shown("zz", "vb(int a) : void")

    def test_middle_of_a_word(self):
        self.app.set_text("a = 1\nlue\n")
        self.app.wait(100)
        self.app.set_cursor(1)
        self.insert("va")
        self.assert_shown("value_1", "value_2")

    def test_list_is_only_for_its_word(self):
        self.insert("v")
        self.assert_shown("value_1", "value_2")
        self.server.muted.add(COMPLETION)
        self.insert(" v")
        self.app.wait(400)
        self.assertEqual( self.get_shown(), [] )

    def test_end_of_the_file(self):
        self.app.set_text("a = 1\n")
        self.app.set_cursor(1)
        self.insert("v")
        self.assert_shown("value_1", "value_2")

    def test_last_line(self):
        """ It has no context classes where it ends. """
        for text, is_shown in [ ("a = 1\n\n", True), ("a = 1\n# \n", False), ("a = 1\nb = '\n", False) ]:
            with self.subTest(text):
                self.app.set_text(text)
                self.app.wait(300)
                self.app.set_cursor( 1, len( text.split("\n")[1] ) )
                self.insert("v")
                self.app.wait(500)
                self.assertEqual( bool( self.get_shown() ), is_shown )

    def test_comment_at_the_end_of_the_file(self):
        self.app.set_text("a = 1\n# ")
        self.app.wait(300)
        self.app.set_cursor(1, 2)
        self.insert("v")
        self.app.wait(400)
        self.assertEqual( self.get_shown(), [] )
