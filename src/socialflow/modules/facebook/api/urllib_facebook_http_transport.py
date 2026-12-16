import ssl
from typing import Mapping
from urllib.request import (
    HTTPSHandler,
    build_opener,
)

from socialflow.core.https_opener_factory import (
    HttpsOpenerFactory,
    NoRedirectHandler as _NoRedirectHandler,
)
from socialflow.core.https_request_executor import HttpsRequestExecutor

from socialflow.modules.facebook.api.facebook_http_transport import (
    FacebookHttpResponse,
    FacebookHttpTransport,
)


class UrllibFacebookHttpTransport(FacebookHttpTransport):
    """HTTPS-only transport for Facebook Graph API requests."""

    def get(
        self,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
    ) -> FacebookHttpResponse:
        return self._request(
            url=url,
            headers=headers,
            timeout=timeout,
            method="GET",
        )

    def post(
        self,
        url: str,
        headers: Mapping[str, str],
        body: bytes,
        timeout: float,
    ) -> FacebookHttpResponse:
        if not isinstance(body, bytes):
            raise ValueError("HTTP request body must be bytes.")

        return self._request(
            url=url,
            headers=headers,
            timeout=timeout,
            method="POST",
            body=body,
        )


    def delete(
        self,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
    ) -> FacebookHttpResponse:
        """Perform an HTTPS DELETE request without following redirects."""
        return self._request(
            url=url,
            headers=headers,
            timeout=timeout,
            method="DELETE",
        )


    @staticmethod
    def _request(
        *,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
        method: str,
        body: bytes | None = None,
    ) -> FacebookHttpResponse:
        return HttpsRequestExecutor.execute(
            url=url,
            headers=headers,
            timeout=timeout,
            method=method,
            body=body,
            response_factory=FacebookHttpResponse,
            opener_factory=lambda: HttpsOpenerFactory.create(
                build_opener=build_opener,
                https_handler=HTTPSHandler,
                create_context=ssl.create_default_context,
                redirect_handler=_NoRedirectHandler,
            ),
        )
