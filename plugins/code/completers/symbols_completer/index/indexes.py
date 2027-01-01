# Python imports

# Lib imports

# Application imports
from ..readers import READERS
from .file_list import FileList
from .project_index import ProjectIndex
from .project_root import ProjectRoot



class Indexes:
    """ One for each project and language that files are open of. """

    def __init__(self):
        super(Indexes, self).__init__()

        self._root: ProjectRoot                            = ProjectRoot()
        self._indexes: dict[tuple[str, str], ProjectIndex] = {}
        self._problems: set[str]                           = set()


    def get(self, file) -> ProjectIndex:
        """ Returns None if it's of a language that we can't read, or isn't saved yet. """
        if not file or file.fpath == "buffer" or not file.ftype in READERS: return None

        kind             = READERS[file.ftype]
        root, is_project = self._root.find(file.fpath)
        key              = (root, kind.extension)

        if not key in self._indexes:
            index = ProjectIndex( root, kind(), FileList(root, is_project, kind.extension) )
            index.set_problem_callback(self.report)
            self._indexes[key] = index

        return self._indexes[key]

    def get_all(self) -> list[ProjectIndex]:
        return list( self._indexes.values() )

    def prepare(self, file):
        """ Has the file's project read, if it isn't yet, or what changed in it. """
        index = self.get(file)
        if index: index.refresh()

    def read_again(self, file):
        """ After it was saved. """
        index = self.get(file)
        if index: index.read_again(file.fpath)

    def report(self, problem: str):
        """ Only once, as it's the same for each file. """
        if problem in self._problems: return

        self._problems.add(problem)
        logger.warning(f"Symbols Completer: {problem}, so not all symbols are known...")

    def close(self):
        for index in self._indexes.values(): index.close()
        self._indexes.clear()
