# Python imports
from dataclasses import asdict

# Lib imports

# Application imports
from ..dto import Configuration, Project
from ..store import Store



class Projects:
    """ Configurations and watches, by the folder of their project. """

    def __init__(self, store: Store):
        super(Projects, self).__init__()

        self.root: str                     = ""
        self.current: Project              = Project()

        self._store: Store                 = store
        self._projects: dict[str, Project] = {}


    def load(self):
        for root, data in self._store.data.get("projects", {}).items():
            configurations = [ Configuration(**item) for item in data["configurations"] ]

            self._projects[root] = Project(
                configurations = configurations,
                selected       = next(
                    (item for item in configurations if item.name == data["selected"]), None
                ),
                watches        = list( data["watches"] )
            )

    def save(self):
        self._store.save("projects", {
            root: {
                "configurations": [ asdict(item) for item in project.configurations ],
                "selected":       project.selected.name if project.selected else "",
                "watches":        list(project.watches)
            }
            for root, project in self._projects.items()
            if project.configurations or project.watches
        })

    def open(self, root: str) -> bool:
        """ Returns False if it's the open one already. """
        if root == self.root: return False

        self.root    = root
        self.current = self._projects.setdefault( root, Project() )

        return True

    def select(self, configuration: Configuration):
        """ 'None' is for the current file. """
        self.current.selected = configuration
        self.save()

    def watch(self, expression: str):
        if expression in self.current.watches: return

        self.current.watches.append(expression)
        self.save()

    def unwatch(self, expression: str):
        if not expression in self.current.watches: return

        self.current.watches.remove(expression)
        self.save()
