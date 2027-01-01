# Python imports

# Lib imports
import gi
gi.require_version('GtkSource', '4')

from gi.repository import GObject
from gi.repository import GtkSource

# Application imports
from .index import Indexes
from .provider_response_cache import ProviderResponseCache



class Provider(GObject.GObject, GtkSource.CompletionProvider):
    """
        Lists what the project itself defines, above what others know.
    """
    __gtype_name__ = 'SymbolsCompletionProvider'

    # Note: The LSP manager then also shows us with its own answers.
    is_shown_with_lsp: bool = True

    def __init__(self, indexes: Indexes):
        super(Provider, self).__init__()

        self.response_cache: ProviderResponseCache = ProviderResponseCache(indexes)


    def get_names(self, context) -> set[str]:
        """ What we list, for others to leave out. """
        return { entry["text"] for entry in self.response_cache.filter_with_context(context) }

    def do_get_name(self):
        return "Project Symbols"

    def do_match(self, context):
        iter    = self.response_cache.get_iter_correctly(context)
        buffer  = iter.get_buffer()
        classes = buffer.get_context_classes_at_iter(iter)

        # Note: There are none at the end of a file, or of its last line, even in a comment.
        if not classes and iter.backward_char():
            # Note: What was just typed there isn't looked at by itself yet.
            buffer.ensure_highlight( iter, buffer.get_end_iter() )
            classes = buffer.get_context_classes_at_iter(iter)

        return classes == ['no-spell-check']

    def do_get_priority(self):
        return 10

    def do_activate_proposal(self, proposal, iter_):
        buffer = iter_.get_buffer()
        # Note: Flag mostly intended for SourceViewsMultiInsertState
        #       to insure marker processes inserted text correctly.
        buffer.is_processing_completion = True
        return False

    def do_get_activation(self):
        """ The context for when a provider will show results """
        return GtkSource.CompletionActivation.USER_REQUESTED | GtkSource.CompletionActivation.INTERACTIVE

    def do_populate(self, context):
        results   = self.response_cache.filter_with_context(context)
        proposals = []

        for entry in results:
            proposals.append(
                self.response_cache.create_completion_item(
                    entry["label"],
                    entry["text"],
                    entry["info"]
                )
            )

        context.add_proposals(self, proposals, True)
