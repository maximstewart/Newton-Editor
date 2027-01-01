# Python imports
import subprocess

# Lib imports
import gi

from gi.repository import GLib

# Application imports



# Note: Without the option it could get in the way of git commands of the user.
GIT: list[str] = ["git", "--no-optional-locks"]



class GitRunner:
    """ Does work that needs git in a thread. Only the last one that was started counts. """

    def __init__(self):
        super(GitRunner, self).__init__()

        self._run: GitRun = None


    def start(self, work: callable, on_done: callable):
        """ 'work' gets a function for running git, and 'on_done' what it returns. """
        self.stop()

        self._run = GitRun()
        self._run.start(work, on_done)

    def stop(self):
        if self._run: self._run.stop()
        self._run = None



class GitRun:
    def __init__(self):
        super(GitRun, self).__init__()

        self._process: subprocess.Popen = None
        self._is_stopped: bool          = False


    @daemon_threaded
    def start(self, work: callable, on_done: callable):
        result = work(self.run_git)
        GLib.idle_add(self._finish, on_done, result)

    def stop(self):
        self._is_stopped = True
        if self._process: self._process.kill()

    def run_git(self, folder: str, *args: str) -> bytes:
        """ Returns None if it failed. """
        # Note: There can be several, so the one before could have been killed.
        if self._is_stopped: return None

        self._process = subprocess.Popen(
            [*GIT, *args],
            cwd    = folder,
            stdin  = subprocess.DEVNULL,
            stdout = subprocess.PIPE,
            stderr = subprocess.PIPE
        )
        # Note: It could have been too early for killing it.
        if self._is_stopped: self._process.kill()

        output, error = self._process.communicate()
        # Note: It's 1 if 'git diff' found something.
        if self._process.returncode in [0, 1]: return output

        if not self._is_stopped:
            logger.debug( f"Git Specter: {error.decode(errors = 'replace').strip()}" )

        return None

    def _finish(self, on_done: callable, result: any) -> bool:
        if not self._is_stopped: on_done(result)
        return False
