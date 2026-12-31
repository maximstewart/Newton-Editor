# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class RegisterDebugAdapterEvent(CodeEvent):
    """
        Adds a language that can be debugged.

        The handler needs these. A config has 'name', 'program', 'arguments',
        'folder', 'environment', 'terminal', 'line', 'host', and 'port'.
            get_default_config(file, root): Returns a dict of what to set in the
                config to debug the file, or 'error' with why it can't be.
            get_server(config):             Returns a dict with a 'command' that
                speaks the Debug Adapter Protocol, or a 'host' and 'port', or an
                'error' with what the user must do to have it. With a 'host',
                'help' tells what to do if nothing is there.
            get_launch_arguments(config):   Returns the server's launch arguments.

        It can also have these, for servers that need it.
            get_line_action(file):         Returns the text of a menu item that runs
                what's at the clicked line, such as a test. Empty if the file has
                nothing like that. The config then has the 'line'.
            get_attach_arguments(config):  Returns the server's attach arguments, for
                a program that runs already. The config then has a 'host' and 'port',
                and nothing about how to start it.
            attach_help:      What the user has to start it with for that.
            prepare(config, on_done):      Gets things ready that take a while.
                'on_done' gets an error or an empty text, in the main thread. The
                rest is only asked for after that.
            get_source(address, on_done):  Gets code that has an address instead of a
                path, such as of a library. 'on_done' gets the text, and an error or an
                empty text, in the main thread. Without it, such calls can't be opened.
            has_same_lines(text):          Returns if lines in such code are the ones
                that the server tells. They aren't if it was decompiled.
            adapt_command(command):        Returns what to run in our terminal, when
                the server asks for it. Has 'args', and maybe 'cwd' and 'env'.
            end_program():                 Ends what runs in our terminal, if that
                takes more than ending the command. It can't wait for it.
            needs_terminal:   'True' has 'terminal' be the path of one to run the
                program in. Else the server must ask us to run the program.
            has_earlier_runs: 'True' if the server can still be running another
                program, which must end before ours can start.
            has_late_answers: 'True' if asking for variables fails until the server
                has them.
            unsupported:      Capabilities that the server claims to have, but
                doesn't. It can also have 'stepOut'.
            evaluate_context: What to ask for if the user evaluates something.
            exception_kinds:  The filters to offer, if not all of them.
            adapt_breakpoint(breakpoint):  Returns what to send to the server.
            adapt_output(category, text):  Returns what to show in the console.
            adapt_variable(variable):      Returns what to show of a variable, or
                'None' to leave it out.
            get_stop_query(reason):        Returns what to evaluate to know more
                about a stop, or an empty text.
            describe_stop(call, value):    Returns what to show about a stop, or an
                empty text. Gets the name of the latest call, and the query's value.
            describe_end(exit_code):       Same, but for the end of the program.
    """
    name: str             = ""
    title: str            = ""
    file_types: list[str] = field( default_factory = list )
    handler: object       = None
