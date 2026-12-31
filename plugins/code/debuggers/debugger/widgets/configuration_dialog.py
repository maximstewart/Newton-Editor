# Python imports
import os
from dataclasses import replace

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import Adapter, Configuration, Project
from .configuration_form import ConfigurationForm



WIDTH: int  = 720
HEIGHT: int = 420



class ConfigurationDialog(Gtk.Dialog):
    """
        The configurations of a project. Changes are kept right away, and the one
        that's picked on closing is what 'Start' runs.
        Escape or focusing anything else closes.
    """

    def __init__(self):
        super(ConfigurationDialog, self).__init__()

        self._project: Project         = None
        self._root: str                = ""
        self._is_browsing: bool        = False
        self._create_default: callable = None
        self._on_close: callable       = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_modal(False)
        self.set_decorated(False)
        self.set_default_size(WIDTH, HEIGHT)
        self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)

    def _setup_signals(self):
        self.connect("delete-event", self._on_delete_event)
        self.connect("focus-out-event", self._on_focus_out_event)
        self.connect("hide", self._on_hide)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        content_area     = self.get_content_area()
        paned            = Gtk.Paned()
        side             = Gtk.Box(orientation = Gtk.Orientation.VERTICAL)
        bttns            = Gtk.Box()
        scroll_win       = Gtk.ScrolledWindow()

        # Name, Configuration
        self.store       = Gtk.ListStore(str, object)
        self.tree_view   = Gtk.TreeView(model = self.store)
        self.form        = ConfigurationForm()
        self.add_bttn    = Gtk.Button(label = "Add")
        self.copy_bttn   = Gtk.Button(label = "Copy")
        self.remove_bttn = Gtk.Button(label = "Remove")
        self.close_bttn  = Gtk.Button(label = "Close")

        self.tree_view.set_headers_visible(False)
        self.tree_view.append_column( self._create_column() )

        bttns.get_style_context().add_class("linked")
        for bttn in [self.add_bttn, self.copy_bttn, self.remove_bttn]:
            bttns.pack_start(bttn, True, True, 0)

        self.close_bttn.set_halign(Gtk.Align.END)
        self.close_bttn.set_margin_top(6)

        scroll_win.set_vexpand(True)
        scroll_win.add(self.tree_view)
        side.add(scroll_win)
        side.add(bttns)

        paned.set_vexpand(True)
        paned.pack1(side, False, False)
        paned.pack2(self.form, True, False)
        content_area.set_border_width(8)
        content_area.add(paned)
        content_area.add(self.close_bttn)

        self._setup_widget_signals()
        content_area.show_all()

    def _setup_widget_signals(self):
        self.form.set_callbacks(self._on_form_changed, self._browse)

        self.tree_view.get_selection().connect("changed", self._on_selection_changed)
        self.add_bttn.connect("clicked", self._on_add)
        self.copy_bttn.connect("clicked", self._on_copy)
        self.remove_bttn.connect("clicked", self._on_remove)
        self.close_bttn.connect("clicked", lambda widget: self.hide())

    def _create_column(self) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText(ellipsize = Pango.EllipsizeMode.END, width_chars = 22)
        return Gtk.TreeViewColumn("", renderer, text = 0)

    def set_callbacks(self, create_default: callable, on_close: callable):
        """
            'create_default' returns a configuration to start from. 'on_close'
            gets the one that's picked, or None.
        """
        self._create_default = create_default
        self._on_close       = on_close

    def set_adapters(self, adapters: list[Adapter]):
        self.form.set_adapters(adapters)

    def open(self, parent: Gtk.Window, project: Project, root: str):
        self._project = project
        self._root    = root

        self.store.clear()
        for configuration in project.configurations:
            self.store.append([ configuration.name, configuration ])

        self._select( project.selected or next( iter(project.configurations), None ) )
        self.set_transient_for(parent)
        self.present()

        # Note: There is nothing else to do here without one.
        if not project.configurations: self._add( self._create_default() )

    def _add(self, configuration: Configuration):
        self._project.configurations.append(configuration)
        self.store.append([ configuration.name, configuration ])
        self._select(configuration)
        self.form.focus()

    def _select(self, configuration: Configuration):
        for row in self.store:
            if not row[1] is configuration: continue

            self.tree_view.set_cursor(row.path, None, False)
            return

        self.form.show_configuration(None)
        self._update_buttons()

    def _get_selected(self) -> Configuration:
        model, itr = self.tree_view.get_selection().get_selected()
        return model[itr][1] if itr else None

    def _update_buttons(self):
        has_selected = bool( self._get_selected() )

        self.copy_bttn.set_sensitive(has_selected)
        self.remove_bttn.set_sensitive(has_selected)

    def _browse(self):
        chooser = Gtk.FileChooserDialog(
            title = "Program", transient_for = self, action = Gtk.FileChooserAction.OPEN
        )
        chooser.add_buttons(
            "Cancel", Gtk.ResponseType.CANCEL, "Open", Gtk.ResponseType.OK
        )
        chooser.set_current_folder(self._root)

        self._is_browsing = True
        response          = chooser.run()
        path              = chooser.get_filename()

        chooser.destroy()
        self._is_browsing = False
        self.present()

        if not response == Gtk.ResponseType.OK or not path: return

        is_inside = path.startswith(f"{self._root}{os.sep}")
        self.form.set_program( os.path.relpath(path, self._root) if is_inside else path )

    def _on_selection_changed(self, selection):
        self.form.show_configuration( self._get_selected() )
        self._update_buttons()

    def _on_form_changed(self):
        model, itr = self.tree_view.get_selection().get_selected()
        if itr: model[itr][0] = model[itr][1].name

    def _on_add(self, widget):
        self._add( self._create_default() )

    def _on_copy(self, widget):
        configuration = self._get_selected()
        self._add( replace(configuration, name = f"{configuration.name} (copy)") )

    def _on_remove(self, widget):
        model, itr = self.tree_view.get_selection().get_selected()
        index      = model.get_path(itr).get_indices()[0]

        self._project.configurations.remove( model[itr][1] )
        model.remove(itr)

        configurations = self._project.configurations
        self._select( configurations[ min(index, len(configurations) - 1) ] if configurations else None )

    def _on_delete_event(self, widget, eve) -> bool:
        # Note: Escape would otherwise destroy the dialog.
        self.hide()
        return True

    def _on_focus_out_event(self, widget, eve) -> bool:
        # Note: The list of languages and our file chooser take the focus too.
        if not self._is_browsing and not Gtk.grab_get_current(): self.hide()
        return False

    def _on_hide(self, widget):
        # Note: Gtk hides it once more as it gets destroyed.
        if not self._project: return

        project       = self._project
        selected      = self._get_selected()
        self._project = None

        # Note: They're told apart by it, once saved.
        names = []
        for configuration in project.configurations:
            configuration.name = self._get_free_name( configuration.name.strip() or "Unnamed", names )
            names.append(configuration.name)

        self._on_close(selected)

    def _get_free_name(self, name: str, names: list[str]) -> str:
        free  = name
        count = 1

        while free in names:
            count += 1
            free   = f"{name} {count}"

        return free
