import re
from typing import Any
from urllib.error import URLError
from urllib.parse import urlencode
from http.client import HTTPException

from socialflow.core.graph_api_response_parser import (
    GraphApiResponseParser,
)
from socialflow.core.graph_api_request_validator import (
    validate_graph_api_request,
)
from socialflow.core.http_timeout_validator import (
    validate_http_timeout,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.api.instagram_http_transport import (
    InstagramHttpResponse,
    InstagramHttpTransport,
)
from socialflow.modules.instagram.api.urllib_instagram_http_transport import (
    UrllibInstagramHttpTransport,
)


_GRAPH_VERSION_PATTERN = re.compile(r"v[1-9][0-9]*\.[0-9]+")


class InstagramGraphClient:
    """Versioned Instagram API client using Facebook Login."""

    BASE_URL = "https://graph.facebook.com"

    def __init__(
        self,
        api_version: str,
        transport: InstagramHttpTransport | None = None,
        timeout: float = 10.0,
    ) -> None:
        if (
            not isinstance(api_version, str)
            or not _GRAPH_VERSION_PATTERN.fullmatch(api_version)
        ):
            raise ValueError("Invalid Instagram Graph API version.")

        validate_http_timeout(timeout)

        self._api_version = api_version
        self._transport = (
            transport
            if transport is not None
            else UrllibInstagramHttpTransport()
        )
        self._timeout = timeout

    def get(
        self,
        path: str,
        access_token: str,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Request a JSON object from the Instagram Graph API."""
        self._validate_request_inputs(path, access_token, params)

        query = urlencode(params or {})
        url = f"{self.BASE_URL}/{self._api_version}/{path}"

        if query:
            url = f"{url}?{query}"

        try:
            response = self._transport.get(
                url=url,
                headers={
                    "Authorization": f"Bearer {access_token.strip()}",
                    "Accept": "application/json",
                },
                timeout=self._timeout,
            )
        except (TimeoutError, URLError, OSError, HTTPException):
            raise InstagramApiError(
                message="Instagram network request failed.",
                is_transient=True,
            ) from None

        return self._parse_response(response)

    def post(
        self,
        path: str,
        access_token: str,
        params: dict[str, str],
    ) -> dict[str, Any]:
        """POST form-encoded data to the Instagram Graph API."""
        if not isinstance(params, dict):
            raise ValueError(
                "Graph API parameters must be a dictionary."
            )

        self._validate_request_inputs(path, access_token, params)

        url = f"{self.BASE_URL}/{self._api_version}/{path}"
        body = urlencode(params).encode("utf-8")

        try:
            response = self._transport.post(
                url=url,
                headers={
                    "Authorization": f"Bearer {access_token.strip()}",
                    "Accept": "application/json",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                body=body,
                timeout=self._timeout,
            )
        except (TimeoutError, URLError, OSError, HTTPException):
            raise InstagramApiError(
                message="Instagram network request failed.",
                is_transient=True,
            ) from None

        return self._parse_response(response)

    @staticmethod
    def _validate_request_inputs(
        path: str,
        access_token: str,
        params: dict[str, str] | None,
    ) -> None:
        """Validate Graph API paths, tokens, and parameters."""
        validate_graph_api_request(
            path,
            access_token,
            params,
            missing_token_message="Instagram access token is required.",
        )

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        return GraphApiResponseParser.optional_int(value)

    @staticmethod
    def _optional_string(value: Any) -> str | None:
        return GraphApiResponseParser.optional_string(value)

    @classmethod
    def _parse_response(
        cls,
        response: InstagramHttpResponse,
    ) -> dict[str, Any]:
        return GraphApiResponseParser.parse(
            response,
            provider_name="Instagram",
            error_factory=InstagramApiError,
            optional_int=cls._optional_int,
            optional_string=cls._optional_string,
        )
