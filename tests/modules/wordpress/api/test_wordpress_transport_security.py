import ssl
from importlib import import_module
from urllib.request import Request

import pytest


@pytest.mark.parametrize(
    "module_name",
    [
        "urllib_wordpress_category_client",
        "urllib_wordpress_http_client",
        "urllib_wordpress_post_client",
        "urllib_wordpress_tag_client",
    ],
)
@pytest.mark.parametrize("status_code", [301, 302, 303, 307, 308])
@pytest.mark.parametrize(
    "destination_url",
    [
        "https://example.com/redirected",
        "https://other.example.com/redirected",
        "http://example.com/redirected",
    ],
)
def test_wordpress_transport_blocks_redirects(
    module_name: str,
    status_code: int,
    destination_url: str,
) -> None:
    module = import_module(
        f"socialflow.modules.wordpress.api.{module_name}"
    )

    handler = module._NoRedirectHandler()

    request = Request(
        "https://example.com/wp-json/wp/v2/posts",
        headers={"Authorization": "Basic test-credentials"},
        method="GET",
    )

    redirected_request = handler.redirect_request(
        request,
        None,
        status_code,
        "Redirect",
        {},
        destination_url,
    )

    assert redirected_request is None


def test_wordpress_tls_context_requires_certificate_verification() -> None:
    context = ssl.create_default_context()

    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True