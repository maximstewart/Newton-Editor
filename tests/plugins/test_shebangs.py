# Python imports
from pathlib import Path
from unittest import mock

# Lib imports
from gi.repository import Gio

# Application imports
from ..harness.cases import NewtonCase



# Note: The line, and the file's language and type for plugins.
LINES: list[tuple[str, str, str]] = [
    ( "#!/bin/sh",                                   "sh",         "shellscript" ),
    ( "#! /bin/bash -e",                             "sh",         "shellscript" ),
    ( "#!/usr/bin/env zsh",                          "sh",         "shellscript" ),
    ( "#!/usr/bin/env -S python3 -u",                "python",     "python" ),
    ( "#!/usr/bin/env -Spython3 -u",                 "python",     "python" ),
    ( "#!/usr/bin/env -i -u HOME LANG=C python3.14", "python",     "python" ),
    ( "#!/opt/python3.14",                           "python",     "python" ),
    ( "#!/usr/bin/env node",                         "js",         "javascript" ),
    ( "#!/usr/bin/env -S deno run",                  "js",         "javascript" ),
    ( "#!/usr/bin/env ts-node",                      "typescript", "typescript" ),
    ( "#!/usr/bin/perl -w",                          "perl",       "perl" ),
    ( "#!/usr/bin/env ruby",                         "ruby",       "ruby" ),
    ( "#!/usr/bin/lua5.4",                           "lua",        "lua" ),
    ( "#!/usr/bin/awk -f",                           "awk",        "awk" ),
    ( "#!/usr/bin/env php8",                         "php",        "php" ),
    ( "#!/usr/bin/fish",                             "fish",       "fish" ),
    ( "#!/usr/bin/env -S godot4 -s",                 "gdscript",   "gdscript" ),
    ( "#!/usr/bin/tclsh8.6",                         "tcl",        "tcl" )
]
UNKNOWN: list[str] = [
    "#!", "#!/", "#! ", "#!/usr/bin/env", "#!/usr/bin/env -S", "#!/usr/bin/env -u",
    "#!/opt/nope", "# !/bin/sh", " #!/bin/sh", ""
]



class Shebangs(NewtonCase):
    """ The first line can name the program that runs a file, if its name doesn't tell. """

    def get_language(self) -> str:
        """ What's highlighted. """
        language = self.app.buffer.get_language()
        return language.get_id() if language else ""

    def assert_type(self, language: str, ftype: str):
        self.assertEqual( (self.get_language(), self.app.file.ftype), (language, ftype) )

    def save_as(self, name: str):
        dialog = mock.Mock( return_value = Gio.File.new_for_path( str(self.folder / name) ) )
        with mock.patch.dict( event_system.subscribers, { "save-file-dialog": [dialog] } ):
            self.app.view.command.exec("save_file_as")

        self.app.wait(50)


    def test_opening(self):
        for index, (line, language, ftype) in enumerate(LINES):
            for end in ["\n", "\r\n", ""]:
                with self.subTest(line = line, end = end):
                    self.app.open( self.write(f"{index}{len(end)}/tool", f"{line}{end}") )
                    self.assert_type(language, ftype)

    def test_unknown(self):
        for index, line in enumerate(UNKNOWN):
            with self.subTest(line = line):
                self.app.open( self.write(f"{index}/tool", f"{line}\necho hi\n") )
                self.assertEqual(self.get_language(), "")

    def test_long_lines(self):
        self.app.open( self.write("tool", "#!/bin/sh " + "x" * 5000) )
        self.assert_type("sh", "shellscript")

    def test_names_matter_more(self):
        for name, language, ftype in [
            ("a.js", "js", "javascript"), ("a.txt", "", "plain"), ("Makefile", "makefile", "makefile")
        ]:
            self.app.open( self.write(name, "#!/bin/sh\n") )
            self.assertEqual( self.get_language(), language )
            self.assertNotEqual(self.app.file.ftype, "python")

    def test_by_content(self):
        """ What the system knows is highlighted too. """
        self.app.open( self.write("page", "<?xml version=\"1.0\"?>\n<a/>\n") )
        self.assert_type("xml", "xml")

    def test_saving(self):
        self.app.open( self.write("tool", "echo hi\n") )
        self.assertEqual(self.get_language(), "")
        self.app.set_text("#!/bin/sh\necho hi\n")
        # Note: Not through the editor's command, as others save like this too.
        self.app.file.save()
        self.assert_type("sh", "shellscript")

        self.app.set_text("#!/usr/bin/env node\n")
        self.app.file.save()
        self.assert_type("js", "javascript")

    def test_saving_as(self):
        self.app.open( self.write("tool", "#!/bin/sh\n") )
        self.save_as("notes.txt")
        self.assert_type("", "plain")
        self.save_as("other")
        self.assert_type("sh", "shellscript")
        self.save_as("page.html")
        self.assert_type("html", "html")

        # Note: What was set by hand is kept, unless the new name tells what it is.
        self.app.view.command.exec_with_args("set_file_type", self.app.view, "sh")
        self.save_as("again")
        self.assert_type("sh", "shellscript")
        self.save_as("page.css")
        self.assert_type("css", "css")

    def test_every_language_can_be_set(self):
        self.app.open( self.write("tool", "x\n") )
        for language_id, _ in self.app.file.types.get_all():
            self.app.view.command.exec_with_args("set_file_type", self.app.view, language_id)
            self.assertEqual(self.get_language(), language_id)
            self.assertNotIn( self.app.file.ftype, ["", "octet-stream"] )
