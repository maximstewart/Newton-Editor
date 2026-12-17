# Python imports

# Lib imports
import gi
gi.require_version('GtkSource', '4')

from gi.repository import GObject
from gi.repository import GtkSource

# Application imports
from core.widgets.code.edit_intent import commit_completion_text

from .provider_response_cache import ProviderResponseCache





class Provider(GObject.GObject, GtkSource.CompletionProvider):
    """
        This code is A python code completion plugin for Newton.
        # NOTE: Some code pulled/referenced from here --> https://github.com/isamert/gedi
    """
    __gtype_name__ = 'PythonCompletionProvider'

    def __init__(self):
        super(Provider, self).__init__()

        self.response_cache: ProviderResponseCache = ProviderResponseCache()


    def do_get_name(self):
        return "Python Code Completion"

    def do_match(self, context):
        word = self.response_cache.get_word(context)
        if not word or len(word) < 2: return False

        iter = self.response_cache.get_iter_correctly(context)
        iter.backward_char()

        ch = iter.get_char()
        # NOTE: Look to re-add or apply supporting logic to use spaces
         # As is it slows down the editor in certain contexts...
        # if not (ch in ('_', '.', ' ') or ch.isalnum()):
        if not (ch in ('_', '.') or ch.isalnum()):
            return False

        buffer = iter.get_buffer()
        if buffer.get_context_classes_at_iter(iter) != ['no-spell-check']:
            return False

        return True

    def do_get_priority(self):
        return 5

    def do_activate_proposal(self, proposal, iter_):
        buffer = iter_.get_buffer()
        text   = proposal.get_text()
        if not text: return False

        marker_manager = getattr(buffer, "marker_manager", None)
        commit_completion_text(buffer, text, marker_manager)
        return True

    def do_get_activation(self):
        """ The context for when a provider will show results """
        return GtkSource.CompletionActivation.INTERACTIVE

    def do_populate(self, context):
        results = self.response_cache.filter_with_context(context)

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
