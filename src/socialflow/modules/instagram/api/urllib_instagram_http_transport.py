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

from socialflow.modules.instagram.api.instagram_http_transport import (
    InstagramHttpResponse,
    InstagramHttpTransport,
)


class UrllibInstagramHttpTransport(InstagramHttpTransport):
    """HTTPS-only transport for Instagram API requests."""

    def get(
        self,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
    ) -> InstagramHttpResponse:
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
    ) -> InstagramHttpResponse:
        if not isinstance(body, bytes):
            raise ValueError("HTTP request body must be bytes.")

        return self._request(
            url=url,
            headers=headers,
            timeout=timeout,
            method="POST",
            body=body,
        )

    @staticmethod
    def _request(
        *,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
        method: str,
        body: bytes | None = None,
    ) -> InstagramHttpResponse:
        return HttpsRequestExecutor.execute(
            url=url,
            headers=headers,
            timeout=timeout,
            method=method,
            body=body,
            response_factory=InstagramHttpResponse,
            opener_factory=lambda: HttpsOpenerFactory.create(
                build_opener=build_opener,
                https_handler=HTTPSHandler,
                create_context=ssl.create_default_context,
                redirect_handler=_NoRedirectHandler,
            ),
        )
