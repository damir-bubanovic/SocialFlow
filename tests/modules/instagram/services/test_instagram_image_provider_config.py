from dataclasses import FrozenInstanceError
from typing import cast

import pytest

from socialflow.modules.instagram.services.instagram_image_provider_config import (
    InstagramImageProviderConfig,
    InstagramImageProviderType,
)


def test_provider_config_defaults_to_unconfigured() -> None:
    config = InstagramImageProviderConfig()

    assert config.provider_type is InstagramImageProviderType.UNCONFIGURED
    assert not config.is_configured()


def test_provider_config_accepts_external_hosting() -> None:
    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.EXTERNAL_HOSTING,
    )

    assert config.is_configured()


def test_provider_config_accepts_self_hosted_storage() -> None:
    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.SELF_HOSTED,
    )

    assert config.is_configured()


def test_provider_config_accepts_facebook_backed_hosting() -> None:
    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    assert config.is_configured()
    assert (
        config.provider_type
        is InstagramImageProviderType.FACEBOOK_BACKED
    )


def test_facebook_backed_provider_type_has_stable_value() -> None:
    assert (
        InstagramImageProviderType.FACEBOOK_BACKED.value
        == "facebook_backed"
    )


def test_facebook_backed_provider_requires_publication_context() -> None:
    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    assert config.requires_publication_context()


@pytest.mark.parametrize(
    "provider_type",
    [
        InstagramImageProviderType.UNCONFIGURED,
        InstagramImageProviderType.EXTERNAL_HOSTING,
        InstagramImageProviderType.SELF_HOSTED,
    ],
)
def test_other_providers_do_not_require_publication_context(
    provider_type: InstagramImageProviderType,
) -> None:
    config = InstagramImageProviderConfig(
        provider_type=provider_type,
    )

    assert not config.requires_publication_context()

def test_provider_config_is_immutable() -> None:
    config = InstagramImageProviderConfig()

    with pytest.raises(FrozenInstanceError):
        setattr(
            config,
            "provider_type",
            InstagramImageProviderType.EXTERNAL_HOSTING,
        )

def test_provider_config_rejects_unknown_provider_type() -> None:
    with pytest.raises(ValueError, match="provider type"):
        InstagramImageProviderConfig(
            provider_type=cast(
                InstagramImageProviderType,
                "unknown",
            ),
        )
