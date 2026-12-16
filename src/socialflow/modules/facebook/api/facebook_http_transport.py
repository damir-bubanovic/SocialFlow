
from dataclasses import dataclass
from typing import Mapping

from socialflow.core.graph_http_transport import (
    GraphHttpTransport,
)


@dataclass(frozen=True, slots=True)
class FacebookHttpResponse:
    """Raw HTTP response from the Facebook Graph API."""

    status_code: int
    body: bytes


class FacebookHttpTransport(
    GraphHttpTransport[FacebookHttpResponse],
):
    """Low-level HTTP transport contract for Facebook."""


    def delete(
        self,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
    ) -> FacebookHttpResponse:
        """Perform an HTTPS DELETE request without following redirects."""
        raise NotImplementedError(
            "DELETE is not supported by this HTTP transport."
        )
