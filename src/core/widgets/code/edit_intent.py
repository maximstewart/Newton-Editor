# Compatibility facade for edit intents.
#
# The implementation lives in EditingController. New code should signal an
# editing intent event or call EditingController methods directly.

from core.widgets.code.controllers.views.states.input_utils import \
    get_printable_char



def _editing_controller():
    from core.widgets.code.controllers.editing_controller import EditingController
    return EditingController()


def _marker_manager(buffer, marker_manager):
    if marker_manager is not None:
        return marker_manager

    return getattr(buffer, "marker_manager", None)


def commit_text_input(buffer, text: str, marker_manager = None):
    return _editing_controller().handle_text_input(
        buffer,
        text,
        marker_manager = _marker_manager(buffer, marker_manager)
    )


def commit_delete_input(
    buffer,
    direction: str,
    marker_manager = None,
    selection_only: bool = False
):
    return _editing_controller().handle_delete_input(
        buffer,
        direction,
        marker_manager = _marker_manager(buffer, marker_manager),
        selection_only = selection_only
    )


def commit_newline_input(buffer, marker_manager = None):
    return _editing_controller().handle_newline_input(
        buffer,
        marker_manager = _marker_manager(buffer, marker_manager)
    )


def commit_completion_text(buffer, text: str, marker_manager = None):
    return _editing_controller().handle_completion_text(
        buffer,
        text,
        marker_manager = _marker_manager(buffer, marker_manager)
    )


def commit_native_insert_mirror(buffer, text: str, marker_manager):
    return _editing_controller().mirror_native_insert(
        buffer, text, marker_manager
    )


def commit_autopair(
    buffer,
    left_block: str,
    right_block: str,
    marker_manager = None
):
    return _editing_controller().handle_autopair(
        buffer,
        left_block,
        right_block,
        marker_manager = _marker_manager(buffer, marker_manager)
    )
