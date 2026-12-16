"""Shared Graph API publication outcome policy."""

from socialflow.core.graph_api_error import GraphApiError


def is_graph_publication_outcome_unknown(
    error: GraphApiError,
) -> bool:
    """Return whether a Graph API error leaves publication unconfirmed."""
    status = error.status_code

    return (
        status is None
        or status == 408
        or not 400 <= status < 500
        or error.code is None
    )
