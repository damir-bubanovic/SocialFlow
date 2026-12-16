import json
from typing import Any, Callable, Protocol

from socialflow.core.graph_api_error import GraphApiError


_TRANSIENT_HTTP_STATUSES = {429, 500, 502, 503, 504}
_TRANSIENT_GRAPH_CODES = {4, 17, 32, 613}


class GraphHttpResponse(Protocol):
    """Read-only response contract required by the Graph parser."""

    @property
    def status_code(self) -> int:
        ...

    @property
    def body(self) -> bytes:
        ...


class GraphApiResponseParser:
    """Validate and decode Graph API responses."""

    @staticmethod
    def optional_int(value: Any) -> int | None:
        if type(value) is int:
            return value
        return None

    @staticmethod
    def optional_string(value: Any) -> str | None:
        if isinstance(value, str):
            return value
        return None

    @staticmethod
    def parse(
        response: GraphHttpResponse,
        *,
        provider_name: str,
        error_factory: type[GraphApiError],
        optional_int: Callable[[Any], int | None],
        optional_string: Callable[[Any], str | None],
    ) -> dict[str, Any]:
        status = response.status_code

        if type(status) is not int or not 100 <= status <= 599:
            raise error_factory(
                message=f"Invalid {provider_name} HTTP response status.",
            )

        if not isinstance(response.body, bytes):
            raise error_factory(
                message=f"Invalid {provider_name} HTTP response body.",
                status_code=status,
            )

        try:
            payload = json.loads(response.body)
        except (ValueError, UnicodeDecodeError, TypeError):
            raise error_factory(
                message=f"Invalid {provider_name} API JSON response.",
                status_code=status,
                is_transient=status in _TRANSIENT_HTTP_STATUSES,
            ) from None

        if not isinstance(payload, dict):
            raise error_factory(
                message=f"Unexpected {provider_name} API response format.",
                status_code=status,
                is_transient=status in _TRANSIENT_HTTP_STATUSES,
            )

        error_payload = payload.get("error")

        if isinstance(error_payload, dict):
            code = optional_int(error_payload.get("code"))
            subcode = optional_int(
                error_payload.get("error_subcode")
            )

            raise error_factory(
                message=f"{provider_name} Graph API returned an error.",
                status_code=status,
                code=code,
                subcode=subcode,
                is_transient=(
                    error_payload.get("is_transient") is True
                    or status in _TRANSIENT_HTTP_STATUSES
                    or code in _TRANSIENT_GRAPH_CODES
                ),
                error_type=optional_string(
                    error_payload.get("type")
                ),
            )

        if status != 200:
            raise error_factory(
                message=f"Unexpected {provider_name} HTTP response status.",
                status_code=status,
                is_transient=status in _TRANSIENT_HTTP_STATUSES,
            )

        return payload
