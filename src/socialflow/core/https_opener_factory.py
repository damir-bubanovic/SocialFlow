from typing import Callable
from urllib.request import (
    HTTPRedirectHandler,
    HTTPSHandler,
    OpenerDirector,
)
from ssl import SSLContext


class NoRedirectHandler(HTTPRedirectHandler):
    """Do not forward authorization headers through redirects."""

    def redirect_request(
        self,
        req,
        fp,
        code,
        msg,
        headers,
        newurl,
    ):
        return None


class HttpsOpenerFactory:
    """Construct an HTTPS opener with certificate validation and no redirects."""

    @staticmethod
    def create(
        *,
        build_opener: Callable[..., OpenerDirector],
        https_handler: Callable[..., HTTPSHandler],
        create_context: Callable[[], SSLContext],
        redirect_handler: Callable[[], HTTPRedirectHandler],
    ) -> OpenerDirector:
        return build_opener(
            https_handler(context=create_context()),
            redirect_handler(),
        )
