# Python imports

# Lib imports
import gi
gi.require_version('GtkSource', '4')

from gi.repository import GObject
from gi.repository import GtkSource

# Application imports
from .companions import leave_out_listed
from .provider_response_cache import ProviderResponseCache



class Provider(GObject.GObject, GtkSource.CompletionProvider):
    """
        This code is an LSP code completion plugin for Newton.
        # NOTE: Some code pulled/referenced from here --> https://github.com/isamert/gedi
    """
    __gtype_name__ = 'LSPProviderV2'

    def __init__(self):
        super(Provider, self).__init__()

        self.response_cache: ProviderResponseCache = None


    def pre_populate(self, context):
        ...

    def do_get_name(self):
        return "LSP Code Completion"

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
        return 5

    def do_activate_proposal(self, proposal, iter_):
        buffer = iter_.get_buffer()
        # Note: Flag mostly intended for SourceViewsMultiInsertState
        #       to insure marker processes inserted text correctly.
        buffer.is_processing_completion = True
        return False

    def do_get_activation(self):
        """ The context for when a provider will show results """
        # return GtkSource.CompletionActivation.NONE
        # return GtkSource.CompletionActivation.USER_REQUESTED
        # return GtkSource.CompletionActivation.INTERACTIVE
        return GtkSource.CompletionActivation.USER_REQUESTED | GtkSource.CompletionActivation.INTERACTIVE

    def do_populate(self, context):
        results   = leave_out_listed( context, self.response_cache.filter_with_context(context) )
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
