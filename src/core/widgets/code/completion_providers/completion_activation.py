# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory



def activate_proposal(provider, proposal, iterator):
    """Route completion acceptance through the editing controller.

    Providers should not mutate the buffer directly. CompletionController binds
    ``edit_emit_to`` on each registered provider so the intent reaches the
    editing controller through the normal controller message bus.
    """
    text = proposal.get_text()
    if not text: return False

    emit_to = getattr(provider, "edit_emit_to", None)
    if emit_to is None: return False

    event = Event_Factory.create_event(
        "completion_accepted",
        buffer = iterator.get_buffer(),
        text   = text,
        reason = "completion"
    )
    emit_to("editing", event)

    return True
