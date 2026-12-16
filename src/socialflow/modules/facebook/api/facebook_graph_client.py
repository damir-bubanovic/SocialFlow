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
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.api.facebook_http_transport import (
    FacebookHttpResponse,
    FacebookHttpTransport,
)
from socialflow.modules.facebook.api.urllib_facebook_http_transport import (
    UrllibFacebookHttpTransport,
)
from socialflow.modules.facebook.api.facebook_multipart_encoder import (
    FacebookMultipartEncoder,
)


_GRAPH_VERSION_PATTERN = re.compile(r"v[1-9][0-9]*\.[0-9]+")


class FacebookGraphClient:
    """Versioned Facebook Graph API client."""

    BASE_URL = "https://graph.facebook.com"

    def __init__(
        self,
        api_version: str,
        transport: FacebookHttpTransport | None = None,
        timeout: float = 10.0,
    ) -> None:
        if (
            not isinstance(api_version, str)
            or not _GRAPH_VERSION_PATTERN.fullmatch(api_version)
        ):
            raise ValueError("Invalid Facebook Graph API version.")

        validate_http_timeout(timeout)

        self._api_version = api_version
        self._transport = (
            transport
            if transport is not None
            else UrllibFacebookHttpTransport()
        )
        self._timeout = timeout

    def get(
        self,
        path: str,
        access_token: str,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Request a JSON object from the Graph API."""

        self._validate_request_inputs(
            path,
            access_token,
            params,
        )

        query = urlencode(params or {})
        url = f"{self.BASE_URL}/{self._api_version}/{path}"

        if query:
            url = f"{url}?{query}"

        try:
            response = self._transport.get(
                url=url,
                headers={
                    "Authorization": (
                        f"Bearer {access_token.strip()}"
                    ),
                    "Accept": "application/json",
                },
                timeout=self._timeout,
            )
        except (TimeoutError, URLError, OSError, HTTPException):
            raise FacebookApiError(
                message="Facebook network request failed.",
                is_transient=True,
            ) from None

        return self._parse_response(response)

    def post(
        self,
        path: str,
        access_token: str,
        params: dict[str, str],
    ) -> dict[str, Any]:
        """POST form-encoded data to the Graph API."""

        if not isinstance(params, dict):
            raise ValueError(
                "Graph API parameters must be a dictionary."
            )

        self._validate_request_inputs(
            path,
            access_token,
            params,
        )

        url = f"{self.BASE_URL}/{self._api_version}/{path}"
        body = urlencode(params).encode("utf-8")

        try:
            response = self._transport.post(
                url=url,
                headers={
                    "Authorization": (
                        f"Bearer {access_token.strip()}"
                    ),
                    "Accept": "application/json",
                    "Content-Type": (
                        "application/x-www-form-urlencoded"
                    ),
                },
                body=body,
                timeout=self._timeout,
            )
        except (TimeoutError, URLError, OSError, HTTPException):
            raise FacebookApiError(
                message="Facebook network request failed.",
                is_transient=True,
            ) from None

        return self._parse_response(response)

    def delete(
        self,
        path: str,
        access_token: str,
    ) -> dict[str, Any]:
        """DELETE a resource through the Facebook Graph API."""

        self._validate_request_inputs(
            path,
            access_token,
            None,
        )

        url = f"{self.BASE_URL}/{self._api_version}/{path}"

        try:
            response = self._transport.delete(
                url=url,
                headers={
                    "Authorization": (
                        f"Bearer {access_token.strip()}"
                    ),
                    "Accept": "application/json",
                },
                timeout=self._timeout,
            )
        except (TimeoutError, URLError, OSError, HTTPException):
            raise FacebookApiError(
                message="Facebook network request failed.",
                is_transient=True,
            ) from None

        return self._parse_response(response)

    def post_multipart(
        self,
        path: str,
        access_token: str,
        fields: dict[str, str],
        filename: str,
        image_data: bytes,
    ) -> dict[str, Any]:
        """POST an image using multipart/form-data."""

        self._validate_request_inputs(
            path,
            access_token,
            fields,
        )

        payload = FacebookMultipartEncoder.encode(
            fields=fields,
            filename=filename,
            image_data=image_data,
        )

        url = f"{self.BASE_URL}/{self._api_version}/{path}"

        try:
            response = self._transport.post(
                url=url,
                headers={
                    "Authorization": (
                        f"Bearer {access_token.strip()}"
                    ),
                    "Accept": "application/json",
                    "Content-Type": payload.content_type,
                },
                body=payload.body,
                timeout=self._timeout,
            )
        except (TimeoutError, URLError, OSError, HTTPException):
            raise FacebookApiError(
                message="Facebook network request failed.",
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
            missing_token_message="Facebook access token is required.",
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
        response: FacebookHttpResponse,
    ) -> dict[str, Any]:
        return GraphApiResponseParser.parse(
            response,
            provider_name="Facebook",
            error_factory=FacebookApiError,
            optional_int=cls._optional_int,
            optional_string=cls._optional_string,
        )
