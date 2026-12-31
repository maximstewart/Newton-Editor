# Python imports
import os
import signal

# Lib imports

# Application imports
from ..dto import RunConfig



class Builder:
    """ Runs the build command of a configuration in the console. """

    def __init__(self):
        super(Builder, self).__init__()

        self._run_command: callable = None
        self._on_done: callable     = None
        self._process_id: int       = None
        # Note: One that was stopped can still tell that it ended.
        self._run_count: int        = 0


    def set_callback(self, run_command: callable):
        """ Gets the command, what to call once it started, and once it ended. """
        self._run_command = run_command

    def start(self, config: RunConfig, on_done: callable):
        """ 'on_done' gets an error or an empty text. Isn't called if stopped. """
        self._run_count += 1
        self._on_done    = on_done
        run_count        = self._run_count

        def on_started(process_id: int, error: str):
            if not run_count == self._run_count:
                self._kill(process_id)
                return

            self._process_id = process_id
            if error: self._end(f"Couldn't build: {error}")

        def on_ended(exit_code: int):
            if not run_count == self._run_count: return
            self._end( f"The build command failed with exit code {exit_code}" if exit_code else "" )

        self._run_command(
            {
                "args": ["/bin/sh", "-c", config.build],
                "cwd":  config.folder,
                "env":  config.environment
            },
            on_started,
            on_ended
        )

    def is_active(self) -> bool:
        return bool(self._on_done)

    def stop(self):
        if not self.is_active(): return

        self._kill(self._process_id)
        self._reset()

    def _end(self, error: str):
        on_done = self._on_done
        self._reset()
        on_done(error)

    def _reset(self):
        self._run_count += 1
        self._on_done    = None
        self._process_id = None

    def _kill(self, process_id: int):
        # Note: The terminal starts it as the leader of its own group.
        if not process_id or process_id <= 1: return

        try:
            os.killpg(process_id, signal.SIGKILL)
        except OSError:
            ...
