from dataclasses import dataclass

from socialflow.core.graph_http_transport import (
    GraphHttpTransport,
)


@dataclass(frozen=True, slots=True)
class InstagramHttpResponse:
    """Raw HTTP response from the Instagram API."""

    status_code: int
    body: bytes


class InstagramHttpTransport(
    GraphHttpTransport[InstagramHttpResponse],
):
    """Low-level HTTP transport contract for Instagram."""
