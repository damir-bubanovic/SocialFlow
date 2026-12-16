import ssl

from socialflow.core.http_timeout_validator import (
    validate_http_timeout,
)
from socialflow.modules.wordpress.api.wordpress_basic_auth import (
    build_wordpress_basic_authorization,
)
from socialflow.core.https_opener_factory import (
    HttpsOpenerFactory,
    NoRedirectHandler as _NoRedirectHandler,
)
from urllib.error import HTTPError
from socialflow.modules.wordpress.api.wordpress_site_url_validator import (
    validate_wordpress_site_url,
)
from urllib.request import (
    HTTPSHandler,
    Request,
    build_opener,
)

from socialflow.modules.wordpress.api.wordpress_http_client import (
    WordPressHttpClient,
    WordPressHttpResponse,
)


class UrllibWordPressHttpClient(WordPressHttpClient):
    """Communicate with WordPress using HTTPS."""

    def __init__(self, timeout: float = 10.0) -> None:
        validate_http_timeout(timeout)

        self._timeout = timeout

    def get_authenticated_user(
        self,
        site_url: str,
        username: str,
        application_password: str,
    ) -> WordPressHttpResponse:
        """Verify WordPress credentials through the REST API."""
        validate_wordpress_site_url(site_url)

        endpoint = (
            site_url.rstrip("/")
            + "/wp-json/wp/v2/users/me"
        )

        authorization = build_wordpress_basic_authorization(
            username, application_password,
        )

        request = Request(
            endpoint,
            headers={
                "Authorization": authorization,
                "Accept": "application/json",
            },
            method="GET",
        )

        opener = HttpsOpenerFactory.create(
            build_opener=build_opener,
            https_handler=HTTPSHandler,
            create_context=ssl.create_default_context,
            redirect_handler=_NoRedirectHandler,
        )

        try:
            with opener.open(
                request,
                timeout=self._timeout,
            ) as response:
                return WordPressHttpResponse(
                    status_code=response.status,
                )
        except HTTPError as error:
            return WordPressHttpResponse(
                status_code=error.code,
            )
