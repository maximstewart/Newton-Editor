# Python imports
import os

from functools import partial

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Pango', '1.0')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from .dto import Commit, Diff, History, Target
from .git import GitRunner, read_diff, read_history
from .key_handler import KeyHandler
from .widgets import CommitList, DiffView



# Note: Shares of the main window, and of this one.
SIZE: float       = 0.9
LIST_WIDTH: float = 0.25
# Note: In milliseconds.
SHOW_DELAY: int   = 50



class GitSpecter(Gtk.Dialog):
    """
        Shows the commits of a file, and what the selected one changed.

        Up and Down select. Control + Up and Down go through the changes.
        Control + Left and Right hide and show the list. Escape, losing focus, and the
        key that opened it close.
    """

    def __init__(self):
        super(GitSpecter, self).__init__()

        self._file                      = None
        self._history: History          = None
        self._target: Target            = None
        # Note: Separate, as picking a commit must not stop reading the others.
        self._history_runner: GitRunner = GitRunner()
        self._diff_runner: GitRunner    = GitRunner()
        self._keys: KeyHandler          = KeyHandler(self)

        self._parent                    = None
        self._size_allocate_id: int     = None
        self._show_id: int              = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_modal(False)
        self.set_decorated(False)
        self.set_vexpand(True)
        self.set_hexpand(True)

    def _setup_signals(self):
        self.connect("delete-event", self._on_delete_event)
        self.connect("focus-out-event", self._on_focus_out_event)
        self.connect("key-press-event", self._keys.on_press)
        self.connect("key-release-event", self._keys.on_release)
        self.connect("hide", self._on_hide)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        content_area     = self.get_content_area()
        header           = Gtk.Box(spacing = 16)
        # Note: Not a stack, as the stylesheet gives these light text for the main window.
        right            = Gtk.Box()
        self.list_bttn   = Gtk.Button()
        self.path_lbl    = Gtk.Label(xalign = 0, ellipsize = Pango.EllipsizeMode.START)
        self.commit_lbl  = Gtk.Label(xalign = 1, ellipsize = Pango.EllipsizeMode.END)
        self.status_lbl  = Gtk.Label()
        self.paned       = Gtk.Paned()
        self.commit_list = CommitList()
        self.diff_view   = DiffView()

        header.set_border_width(6)
        # Note: Keys are for the window, and Space would press it.
        self.list_bttn.set_can_focus(False)
        header.pack_start(self.list_bttn, False, False, 0)
        header.pack_start(self.path_lbl, True, True, 0)
        header.pack_start(self.commit_lbl, True, True, 0)

        self.status_lbl.set_hexpand(True)
        right.set_vexpand(True)
        right.add(self.diff_view)
        right.add(self.status_lbl)

        self.paned.pack1(self.commit_list, False, False)
        self.paned.pack2(right, True, False)

        content_area.add(header)
        content_area.add(self.paned)

        self._setup_widget_signals()

        content_area.show_all()
        self._show_status("")
        self.show_list(True)

    def _setup_widget_signals(self):
        self.commit_list.set_callback(self._on_select)
        self.list_bttn.connect("clicked", self._on_list_clicked)

    def map_parent(self, parent):
        self._parent           = parent
        self._size_allocate_id = parent.connect("size-allocate", self._on_parent_resize)

        self.set_transient_for(parent)

    def tear_down(self):
        self.hide()
        self._parent.disconnect(self._size_allocate_id)
        self.destroy()

    def toggle(self, file, scheme):
        if self.is_visible():
            self.hide()
            return

        self.open(file, scheme)

    def open(self, file, scheme, target: Target = None):
        """
            The text is the one it has now, and doesn't follow later edits. Starts
            at the newest commit without a target.
        """
        # Note: Forgets the other file, if it's open.
        self.hide()

        buffer       = file.buffer
        text         = buffer.get_text(*buffer.get_bounds(), True)
        self._file   = file
        self._target = target or Target()

        self.path_lbl.set_text( file.fpath.replace(os.path.expanduser("~"), "~", 1) )
        self.diff_view.set_look( scheme, buffer.get_language() )

        # Note: The main window may not have changed its size since we were loaded.
        self._fit_to_parent()
        self.show()

        if file.fpath == "buffer":
            self._show_status("Not saved yet")
            return

        self._show_status("")
        self._history_runner.start(
            partial(read_history, path = file.fpath, text = text), self._on_history
        )

    def show_list(self, is_shown: bool):
        """ Stays that way when it's opened again. Keys still select while it's hidden. """
        self.commit_list.set_visible(is_shown)

        icon = "go-previous-symbolic" if is_shown else "go-next-symbolic"
        self.list_bttn.set_image( Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.MENU) )
        self.list_bttn.set_tooltip_text(
            "Hide the commits (Control + Left)" if is_shown
            else "Show the commits (Control + Right)"
        )

    def close_file(self, file):
        """ Does nothing if another one is shown. """
        if file is self._file: self.hide()

    def _on_list_clicked(self, widget):
        self.show_list( not self.commit_list.get_visible() )

    def _on_history(self, history: History):
        self._history = history
        if history.status: self._show_status(history.status)

        index = self._get_start(history)
        self.commit_list.show_commits(history.commits, index)
        if index is None: self._show_status(f"{self._target.commit_id[:7]} isn't in the list")

    def _get_start(self, history: History) -> int:
        """ The place of the commit to start at, or None if it isn't there. """
        if not self._target.commit_id or not history.commits: return 0

        ids = [ commit.id for commit in history.commits ]
        return ids.index(self._target.commit_id) if self._target.commit_id in ids else None

    def _on_select(self, commit: Commit):
        # Note: Holding an arrow key would otherwise load every commit on the way.
        self._stop_showing()
        self._show_id = GLib.timeout_add(SHOW_DELAY, self._read_diff, commit)

    def _read_diff(self, commit: Commit) -> bool:
        self._show_id = None
        self._diff_runner.start(
            partial(read_diff, history = self._history, commit = commit),
            partial(self._show_diff, commit)
        )

        return False

    def _show_diff(self, commit: Commit, diff: Diff):
        details = [ commit.get_title(), commit.get_origin() ]
        if not diff.status and not diff.changes: details.append("No changes to the text")

        self.commit_lbl.set_text( " · ".join( filter(None, details) ) )

        if diff.status:
            self._show_status(diff.status)
            return

        if commit.is_uncommitted:
            self.diff_view.set_titles("Last commit", "Editor")
        else:
            self.diff_view.set_titles(f"Before {commit.short_id}", commit.short_id)

        self.status_lbl.hide()
        self.diff_view.show()

        is_target = commit.id == self._target.commit_id
        self.diff_view.show_diff(diff, self._target.line if is_target else 0)

    def _show_status(self, text: str):
        self.status_lbl.set_text(text)
        self.diff_view.hide()
        self.status_lbl.show()

    def _stop_showing(self):
        if self._show_id: GLib.source_remove(self._show_id)

        self._show_id = None
        self._diff_runner.stop()

    def _on_hide(self, widget):
        self._history_runner.stop()
        self._stop_showing()

        self._file    = None
        self._history = None
        self.commit_lbl.set_text("")
        self.commit_list.show_commits([])
        self.diff_view.show_diff( Diff() )

    def _on_delete_event(self, widget, eve) -> bool:
        self.hide()
        return True

    def _on_focus_out_event(self, widget, eve):
        self.hide()

    def _on_parent_resize(self, parent, allocation):
        self._fit_to_parent()

    def _fit_to_parent(self):
        parent_x, parent_y          = self._parent.get_position()
        parent_width, parent_height = self._parent.get_size()
        if parent_width == 0 or parent_height == 0: return

        width  = int(parent_width  * SIZE)
        height = int(parent_height * SIZE)

        self.resize(width, height)
        self.move(
            parent_x + (parent_width  - width)  // 2,
            parent_y + (parent_height - height) // 2
        )
        # Note: Only the first time, as the user can drag the handle.
        if not self.paned.get_property("position-set"):
            self.paned.set_position( int(width * LIST_WIDTH) )
