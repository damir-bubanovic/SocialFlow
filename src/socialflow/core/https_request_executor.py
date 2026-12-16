import math
from typing import Callable, Mapping, TypeVar
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import OpenerDirector, Request

from socialflow.core.https_media_url_validator import (
    validate_https_media_url,
)


_ResponseT = TypeVar("_ResponseT")


class HttpsRequestExecutor:
    """Execute HTTPS requests with shared validation and response handling."""

    @staticmethod
    def execute(
        *,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
        method: str,
        response_factory: Callable[..., _ResponseT],
        opener_factory: Callable[[], OpenerDirector],
        body: bytes | None = None,
    ) -> _ResponseT:
        if not isinstance(url, str) or "#" in url:
            raise ValueError("A valid HTTPS URL is required.")

        try:
            parsed = urlsplit(url)
        except ValueError:
            raise ValueError("A valid HTTPS URL is required.") from None

        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError("A valid HTTPS URL is required.")

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError(
                "HTTP timeout must be positive and finite."
            )

        try:
            port = parsed.port
        except ValueError:
            raise ValueError(
                "Invalid HTTPS URL port."
            ) from None

        if port is not None and not 1 <= port <= 65535:
            raise ValueError(
                "Invalid HTTPS URL port."
            )

        try:
            validate_https_media_url(url)
        except ValueError:
            raise ValueError("A valid HTTPS URL is required.") from None

        request = Request(
            url,
            data=body,
            headers=dict(headers),
            method=method,
        )

        opener = opener_factory()

        try:
            with opener.open(request, timeout=timeout) as response:
                return response_factory(
                    status_code=response.status,
                    body=response.read(),
                )
        except HTTPError as error:
            try:
                response_body = error.read()
            finally:
                error.close()

            return response_factory(
                status_code=error.code,
                body=response_body,
            )
