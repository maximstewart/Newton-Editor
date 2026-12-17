# Python imports
import re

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
        This is a Snippits Completion Provider.
        # NOTE: used information from here --> https://warroom.rsmus.com/do-that-auto-complete/
    """
    __gtype_name__ = 'SnippetsCompletionProvider'

    def __init__(self):
        super(Provider, self).__init__()

        self.response_cache: ProviderResponseCache = ProviderResponseCache()


    def do_get_name(self):
        return 'Snippits Completion'

    def do_match(self, context):
        word = self.response_cache.get_word(context)
        if not word or len(word) < 2: return False

        return True

    def do_get_priority(self):
        return 2

    def do_activate_proposal(self, proposal, iter_):
        buffer = iter_.get_buffer()
        text   = proposal.get_text()
        if not text: return False

        marker_manager = getattr(buffer, "marker_manager", None)
        commit_completion_text(buffer, text, marker_manager)
        return True

    def do_get_activation(self):
        """ The context for when a provider will show results """
        # return GtkSource.CompletionActivation.NONE
        return GtkSource.CompletionActivation.USER_REQUESTED
        # return GtkSource.CompletionActivation.INTERACTIVE

    def do_populate(self, context):
        word      = self.response_cache.get_word(context)
        results   = self.response_cache.filter(word)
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
