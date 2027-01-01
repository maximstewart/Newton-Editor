# Python imports
import sys

# Lib imports

# Application imports
from .messages import ERROR, WARNING, get_diagnostic, get_edit, get_error, get_range
from .partagaz_case import LOOKING, SOURCE, PartagazCase



ACTION: str  = "textDocument/codeAction"
RUN: str     = "workspace/executeCommand"
RESOLVE: str = "codeAction/resolve"
COMMAND: str = "server.run"
START: dict  = get_range(0, 0, 0, 0)



class FixesCase(PartagazCase):
    capabilities = {
        "codeActionProvider":     { "resolveProvider": True },
        "executeCommandProvider": { "commands": [COMMAND] }
    }

    def setUp(self):
        super(FixesCase, self).setUp()

        self.diagnostic = get_diagnostic(
            WARNING, 0, 7, "unused", source = "ruff", code = "F401", data = { "k": 1 }
        )
        self.report(self.diagnostic)
        self.panel.open()
        self.clear_log()

    def insert(self, text: str) -> dict:
        """ An edit at the start of the file. """
        return get_edit( self.path, (START, text) )

    def list_fixes(self, *fixes: dict):
        self.server.answers[ACTION] = list(fixes)
        self.panel._update_fixes()
        self.wait_for_fixes()

    def wait_for_fixes(self):
        self.app.wait_for(
            lambda: self.get_fixes() and not self.get_fixes()[0][0] == LOOKING, "the fixes"
        )

    def pick(self, index: int = 0):
        fixes = self.panel.fixes_list.list_box
        fixes.emit( "row-activated", fixes.get_row_at_index(index) )
        self.app.wait(50)
        self.app.step()

    def assert_refused(self, reason: str):
        """ That the fix wasn't applied, and that the user is told why. """
        self.app.wait_for(lambda: self.get_log(), "the message")
        self.assertIn( reason, self.get_log()[-1][2] )
        self.expect_error(reason)
        self.assert_text(SOURCE)



class Listing(FixesCase):
    def get_requests(self) -> list[str]:
        """ The message of the finding that each request was for. """
        return [
            params["context"]["diagnostics"][0]["message"]
            for params in self.server.get_params(ACTION)
        ]


    def test_list(self):
        self.list_fixes(
            { "title": "Other command", "command": { "command": "z" } },
            { "title": "Best", "isPreferred": True, "edit": self.insert("x") },
            { "title": "Later", "data": 1 },
            { "title": "Nothing" }
        )
        self.assertEqual( self.get_fixes(), [
            ( "Best", True ), ( "Other command  (not supported)", False ),
            ( "Later", True ), ( "Nothing  (not supported)", False )
        ] )

        params = self.server.get_params(ACTION)[-1]
        self.assertEqual(params["range"], self.diagnostic["range"])
        self.assertEqual(
            params["context"], { "diagnostics": [self.diagnostic], "only": ["quickfix"] }
        )

    def test_none(self):
        self.list_fixes()
        self.assertEqual( self.get_fixes(), [ ("No fixes available...", False) ] )

    def test_server_fails(self):
        self.server.errors[ACTION] = get_error("KeyError: x\nTraceback")
        self.list_fixes()
        self.assertEqual( self.get_fixes(), [ ("The server failed: KeyError: x", False) ] )
        self.assert_logged( ("python", "Error", f"'{ACTION}' failed: KeyError: x") )
        self.expect_error("KeyError")

    def test_server_does_not_answer(self):
        self.server.muted.add(ACTION)
        self.panel._update_fixes()
        self.assertEqual( self.get_fixes(), [ (LOOKING, False) ] )
        self.assert_soon( self.get_fixes, [ ("No answer from the server...", False) ] )

    def test_asks_only_for_the_last_one_selected(self):
        names = ["f0", "f1", "f2"]
        self.report(*[ get_diagnostic(ERROR, 1, i, name) for i, name in enumerate(names) ])
        self.wait_for_fixes()
        self.server.messages.clear()

        for name in names:
            self.select_finding(name)
            self.app.wait(20)

        self.wait_for_fixes()
        self.assertEqual( self.get_requests(), ["f2"] )

    def test_answer_for_another_one(self):
        self.list_fixes({ "title": "right", "edit": {} , "data": 1 })
        finding = self.panel._get_selected()
        self.report( get_diagnostic(ERROR, 1, 0, "next") )
        self.select_finding("next")
        self.wait_for_fixes()
        listed  = self.get_fixes()

        self.panel.fixes_list.show_fixes( finding, [ { "title": "late" } ] )
        self.assertEqual(self.get_fixes(), listed)

    def test_late_answer_of_the_server(self):
        self.server.muted.add(ACTION)
        for count in (1, 2):
            self.panel._update_fixes()
            self.app.wait_for(
                lambda: len( self.server._unanswered.get(ACTION, []) ) == count, "the request"
            )

        self.server.answer( ACTION, [ { "title": "late", "edit": {} } ], index = 0 )
        self.app.wait(200)
        self.assertEqual( self.get_fixes(), [ (LOOKING, False) ] )
        self.server.answer( ACTION, [ { "title": "right", "edit": self.insert("x") } ] )
        self.assert_soon( self.get_fixes, [ ("right", True) ] )

    def test_new_report_asks_again(self):
        self.list_fixes({ "title": "one", "data": 1 })
        self.server.messages.clear()

        self.report( get_diagnostic(ERROR, 0, 0, "else"), path = "/C.java" )
        self.select_finding("unused")
        self.wait_for_fixes()
        self.server.messages.clear()
        self.report( get_diagnostic(ERROR, 1, 0, "else"), path = "/C.java" )
        self.app.wait(400)
        self.assertEqual( self.get_requests(), [], "It's about another file" )

        self.report(self.diagnostic)
        self.app.wait(400)
        self.assertEqual( self.get_requests(), ["unused"] )
        self.assertEqual( self.get_fixes(), [ ("one", True) ] )

    def test_hidden_panel_asks_nothing(self):
        self.panel.close()
        self.assertEqual( self.get_fixes(), [] )
        self.assertIs( self.app.window.get_focus(), self.app.view )
        self.server.messages.clear()

        self.report( get_diagnostic(ERROR, 0, 0, "new") )
        self.app.wait(400)
        self.assertEqual( self.get_requests(), [] )

        self.panel.toggle()
        self.wait_for_fixes()
        self.assertEqual( self.get_requests(), ["new"] )
        self.assertIs( self.app.window.get_focus(), self.panel.tree_view )

    def test_focus_stays_in_the_fixes(self):
        self.list_fixes({ "title": "one", "data": 1 })
        self.panel.fixes_list.list_box.get_row_at_index(0).grab_focus()
        self.report(self.diagnostic)
        self.app.wait(50)
        self.wait_for_fixes()
        self.assertIs(
            self.app.window.get_focus(), self.panel.fixes_list.list_box.get_row_at_index(0)
        )



class Unsupported(FixesCase):
    capabilities = {}

    def test_it_says_so(self):
        self.wait_for_fixes()
        self.assertEqual(
            self.get_fixes(), [ ("The 'python' language server doesn't support fixes...", False) ]
        )
        self.assertNotIn( ACTION, self.server.get_methods() )



class Applying(FixesCase):
    def test_edits(self):
        self.list_fixes({ "title": "fix", "edit": { "documentChanges": [ {
            "textDocument": { "uri": self.path.as_uri(), "version": None },
            "edits":        [
                { "range": get_range(0, 0, 1, 0), "newText": "" },
                { "range": get_range(1, 8, 1, 8), "newText": "x" },
                { "range": get_range(1, 8, 1, 8), "newText": "y" }
            ]
        } ] } })
        self.server.messages.clear()
        self.pick()

        fixed = 'print("éxy")\n'
        self.assert_text(fixed)
        self.assert_soon( lambda: self.server.documents[ self.path.as_uri() ], fixed )
        self.app.wait(600)
        self.assertNotIn( "textDocument/completion", self.server.get_methods() )
        self.assert_one_undo(SOURCE, fixed)

    def test_edits_that_come_later(self):
        self.server.answers[RESOLVE] = {
            "title": "fix", "edit": get_edit( self.path, (get_range(1, 0, 1, 5), "PRINT") )
        }
        self.list_fixes({ "title": "fix", "data": 1 })
        self.pick()
        self.assert_soon( lambda: self.app.text, SOURCE.replace("print", "PRINT") )

        self.undo()
        self.wait_for_fixes()
        self.clear_log()
        self.server.errors[RESOLVE] = get_error("no idea")
        self.list_fixes({ "title": "fix", "data": 1 })
        self.pick()
        self.assert_refused("Couldn't apply fix, no idea")

    def test_file_that_is_not_open(self):
        self.report()
        self.report( get_diagnostic(ERROR, 0, 0, "there"), path = self.other )
        self.list_fixes({
            "title": "fix", "edit": get_edit( self.other, (get_range(0, 0), "zz") )
        })
        self.pick()
        self.assert_soon( lambda: self.app.file.fpath, str(self.other) )
        self.assert_soon( lambda: self.app.text, "zz = 1\ny = 2\n" )
        self.assertEqual(
            self.other.read_text(), "x = 1\ny = 2\n", "Saving is up to the user"
        )

    def test_refused_edits(self):
        two   = self.insert("Z")
        two["changes"]["file:///elsewhere.py"] = two["changes"][ self.path.as_uri() ]
        fixes = [
            ( "isn't open", two ),
            ( "renames", { "documentChanges": [ { "kind": "rename" } ] } ),
            ( "overlap", get_edit(
                self.path, (get_range(0, 0, 0, 5), "a"), (get_range(0, 2, 0, 6), "b")
            ) )
        ]

        for reason, edit in fixes:
            with self.subTest(reason = reason):
                self.clear_log()
                self.list_fixes({ "title": "fix", "edit": edit })
                self.pick()
                self.assert_refused(reason)

    def test_text_that_changed_since(self):
        self.list_fixes({ "title": "fix", "edit": self.insert("Z") })
        self.app.buffer.insert( self.app.buffer.get_start_iter(), "# x\n" )
        self.pick()
        self.app.wait_for(lambda: self.get_log(), "the message")
        self.assertIn( "has changed since", self.get_log()[-1][2] )
        self.expect_error("has changed since")
        self.assert_text(f"# x\n{SOURCE}")

    def test_places_in_lines(self):
        """ Servers count in UTF-16 units, and also take \\r\\n for a line end. """
        edits  = sys.modules["lsp_manager.fixes.text_edits"].TextEdits([
            { "range": get_range(0, 2), "newText": "x" },
            { "range": get_range(1, 1, 9, 9), "newText": "y" }
        ])
        ranges = edits._to_ranges("\U0001F600ab\r\ncd")
        self.assertEqual( ranges, [ (1, 2, "x"), (6, 7, "y") ] )

    def test_partagaz_unloaded_before_the_answer(self):
        self.server.muted.add(ACTION)
        self.panel._update_fixes()
        self.app.wait_for(
            lambda: len( self.server._unanswered.get(ACTION, []) ), "the request"
        )
        self.app.unload_plugin("partagaz")
        self.server.answer( ACTION, [ { "title": "late", "edit": self.insert("Z") } ] )
        self.app.wait(200)
        self.assertEqual(self.get_state("python"), "Ready")

        self.server.muted.clear()
        self.app.load_plugin("partagaz")
        self.app.wait_for(lambda: self.get_findings(), "the findings")
        self.panel.open()
        self.list_fixes({ "title": "fix", "edit": self.insert("Z") })
        self.pick()
        self.assert_text(f"Z{SOURCE}")



class Commands(FixesCase):
    """ Fixes that the server makes itself, by asking for edits. """

    def ask_for_edit(self, text: str) -> str:
        return self.server.ask(
            "python", "workspace/applyEdit", { "edit": self.insert(text) }
        )

    def is_applied(self, request_id: str) -> bool:
        self.app.wait_for(lambda: request_id in self.server.replies, "the reply")
        return self.server.replies[request_id]["result"]["applied"]


    def test_commands(self):
        command = { "title": "t", "command": COMMAND, "arguments": [ { "a": 1 } ] }
        for fix, text, arguments in [
            ( { "title": "run", "command": command },  f"21{SOURCE}", [ { "a": 1 } ] ),
            ( { "title": "bare", "command": COMMAND }, f"21{SOURCE}", [] ),
            (
                { "title": "both", "command": command, "edit": self.insert("E") },
                f"21E{SOURCE}", [ { "a": 1 } ]
            )
        ]:
            with self.subTest(title = fix["title"]):
                requests = []
                self.server.answers[RUN] = lambda params: requests.extend(
                    self.ask_for_edit(text) for text in ("1", "2")
                )
                self.app.set_text(SOURCE)
                self.app.wait(600)
                self.list_fixes(fix)
                self.pick()
                self.assert_soon(lambda: self.app.text, text)

                self.assertTrue( all( self.is_applied(request) for request in requests ) )
                self.assertEqual(
                    self.server.get_params(RUN)[-1],
                    { "command": COMMAND, "arguments": arguments }
                )
                self.assertEqual( self.server.documents[ self.path.as_uri() ], text )

    def test_edits_that_nobody_asked_for(self):
        self.assertFalse( self.is_applied( self.ask_for_edit("HACK") ) )

        # Note: One was picked, but its command wasn't sent yet.
        self.server.muted.add(RESOLVE)
        self.list_fixes({ "title": "later", "data": 1 })
        self.pick()
        self.assertFalse( self.is_applied( self.ask_for_edit("HACK") ) )
        self.server.answer( RESOLVE, { "title": "later", "command": { "command": "z" } } )
        self.assert_refused("isn't supported")
        self.clear_log()

        self.server.errors[RUN] = get_error("broke")
        self.list_fixes({ "title": "run", "command": COMMAND })
        self.pick()
        self.assert_refused("Couldn't apply fix, broke")
        self.assertFalse( self.is_applied( self.ask_for_edit("HACK") ) )
        self.assert_text(SOURCE)

    def test_report_while_it_runs(self):
        self.server.muted.add(RUN)
        self.list_fixes({ "title": "run", "command": COMMAND })
        self.pick()

        self.assertTrue( self.is_applied( self.ask_for_edit("1") ) )
        self.report( get_diagnostic(ERROR, 0, 0, "new") )
        self.wait_for_fixes()
        self.assertTrue( self.is_applied( self.ask_for_edit("2") ) )
        self.assert_text(f"21{SOURCE}")

        self.server.answer(RUN)
        self.app.wait(100)
        self.assertFalse( self.is_applied( self.ask_for_edit("3") ), "The command is done" )
