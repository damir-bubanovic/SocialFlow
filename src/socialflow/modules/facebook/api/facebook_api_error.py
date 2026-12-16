from dataclasses import dataclass

from socialflow.core.graph_api_error import GraphApiError


@dataclass(slots=True)
class FacebookApiError(GraphApiError):
    """A structured failure returned by the Facebook Graph API."""

    _provider_name = "Facebook"
