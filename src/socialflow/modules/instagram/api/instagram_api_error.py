from dataclasses import dataclass

from socialflow.core.graph_api_error import GraphApiError


@dataclass(slots=True)
class InstagramApiError(GraphApiError):
    """A structured failure returned by the Instagram API."""

    _provider_name = "Instagram"
