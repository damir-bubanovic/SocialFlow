from abc import ABC, abstractmethod
from typing import Generic, Mapping, TypeVar


_ResponseT = TypeVar("_ResponseT", covariant=True)


class GraphHttpTransport(ABC, Generic[_ResponseT]):
    """Common HTTPS transport contract for Graph API requests."""

    @abstractmethod
    def get(
        self,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
    ) -> _ResponseT:
        """Perform an HTTPS GET request without following redirects."""

    @abstractmethod
    def post(
        self,
        url: str,
        headers: Mapping[str, str],
        body: bytes,
        timeout: float,
    ) -> _ResponseT:
        """Perform an HTTPS POST request without following redirects."""
