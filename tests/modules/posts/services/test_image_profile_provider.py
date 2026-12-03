import pytest
from typing import cast

from socialflow.modules.posts.services.default_image_profiles import (
    DEFAULT_IMAGE_PROFILES,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services.image_processor import ImageDimensions
from socialflow.modules.posts.services.image_profile import ImageProfile
from socialflow.modules.posts.services.image_profile_provider import (
    ImageProfileProvider,
)


def test_image_profile_provider_returns_configured_profile() -> None:
    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=1080,
            height=1350,
        ),
        output_format="JPEG",
    )

    provider = ImageProfileProvider(
        profiles={
            PublishingDestination.INSTAGRAM: profile,
        }
    )

    result = provider.profile_for(
        PublishingDestination.INSTAGRAM,
    )

    assert result == profile


def test_image_profile_provider_rejects_unconfigured_destination() -> None:
    provider = ImageProfileProvider()

    with pytest.raises(
        ValueError,
        match="No image profile configured for: wordpress",
    ):
        provider.profile_for(
            PublishingDestination.WORDPRESS,
        )

def test_image_profile_provider_can_use_default_profiles() -> None:
    provider = ImageProfileProvider(
        profiles=DEFAULT_IMAGE_PROFILES,
    )

    profile = provider.profile_for(
        PublishingDestination.INSTAGRAM,
    )

    assert profile.maximum_dimensions == ImageDimensions(
        width=1080,
        height=1350,
    )
    assert profile.output_format == "JPEG"

def test_image_profile_provider_preserves_original_profile() -> None:
    original = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=1080,
            height=1350,
        ),
        output_format="JPEG",
    )

    replacement = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=2048,
            height=2048,
        ),
        output_format="PNG",
    )

    profiles = {
        PublishingDestination.INSTAGRAM: original,
    }

    provider = ImageProfileProvider(profiles=profiles)

    profiles[PublishingDestination.INSTAGRAM] = replacement

    assert provider.profile_for(
        PublishingDestination.INSTAGRAM
    ) is original


def test_image_profile_provider_preserves_removed_profile() -> None:
    profile = DEFAULT_IMAGE_PROFILES[
        PublishingDestination.INSTAGRAM
    ]

    profiles = {
        PublishingDestination.INSTAGRAM: profile,
    }

    provider = ImageProfileProvider(profiles=profiles)

    profiles.clear()

    assert provider.profile_for(
        PublishingDestination.INSTAGRAM
    ) is profile


def test_image_profile_provider_ignores_later_added_profile() -> None:
    profiles = {
        PublishingDestination.FACEBOOK: DEFAULT_IMAGE_PROFILES[
            PublishingDestination.FACEBOOK
        ],
    }

    provider = ImageProfileProvider(profiles=profiles)

    profiles[PublishingDestination.INSTAGRAM] = (
        DEFAULT_IMAGE_PROFILES[PublishingDestination.INSTAGRAM]
    )

    with pytest.raises(
        ValueError,
        match="No image profile configured for: instagram",
    ):
        provider.profile_for(
            PublishingDestination.INSTAGRAM
        )


def test_image_profile_provider_preserves_empty_configuration() -> None:
    profiles: dict[PublishingDestination, ImageProfile] = {}

    provider = ImageProfileProvider(profiles=profiles)

    profiles[PublishingDestination.INSTAGRAM] = (
        DEFAULT_IMAGE_PROFILES[PublishingDestination.INSTAGRAM]
    )

    with pytest.raises(
        ValueError,
        match="No image profile configured for: instagram",
    ):
        provider.profile_for(
            PublishingDestination.INSTAGRAM
        )

@pytest.mark.parametrize(
    "destination",
    [
        None,
        "",
        "instagram",
        "facebook",
        "wordpress",
        123,
        True,
        object(),
    ],
)
def test_image_profile_provider_rejects_invalid_destination_key(
    destination: object,
) -> None:
    profile = DEFAULT_IMAGE_PROFILES[
        PublishingDestination.INSTAGRAM
    ]

    with pytest.raises(
        TypeError,
        match="Image profile destination must be a PublishingDestination",
    ):
        ImageProfileProvider(
            profiles={
                cast(PublishingDestination, destination): profile,
            },
        )


@pytest.mark.parametrize(
    "profile",
    [
        None,
        "",
        "JPEG",
        123,
        True,
        [],
        {},
        object(),
        ImageDimensions(width=1080, height=1350),
    ],
)
def test_image_profile_provider_rejects_invalid_profile_value(
    profile: object,
) -> None:
    with pytest.raises(
        TypeError,
        match="Image profile must be an ImageProfile instance",
    ):
        ImageProfileProvider(
            profiles={
                PublishingDestination.INSTAGRAM: cast(
                    ImageProfile,
                    profile,
                ),
            },
        )


def test_image_profile_provider_rejects_mixed_invalid_configuration() -> None:
    with pytest.raises(
        TypeError,
        match="Image profile must be an ImageProfile instance",
    ):
        ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: (
                    DEFAULT_IMAGE_PROFILES[
                        PublishingDestination.FACEBOOK
                    ]
                ),
                PublishingDestination.INSTAGRAM: cast(
                    ImageProfile,
                    None,
                ),
            },
        )


def test_image_profile_provider_accepts_all_default_profiles() -> None:
    provider = ImageProfileProvider(
        profiles=DEFAULT_IMAGE_PROFILES,
    )

    for destination, profile in DEFAULT_IMAGE_PROFILES.items():
        assert provider.profile_for(destination) is profile

@pytest.mark.parametrize(
    "profiles",
    [
        "",
        "instagram",
        123,
        True,
        False,
        [],
        (),
        object(),
        [
            (
                PublishingDestination.INSTAGRAM,
                DEFAULT_IMAGE_PROFILES[
                    PublishingDestination.INSTAGRAM
                ],
            ),
        ],
    ],
)
def test_image_profile_provider_rejects_invalid_configuration_type(
    profiles: object,
) -> None:
    with pytest.raises(
        TypeError,
        match="Image profile configuration must be a dictionary",
    ):
        ImageProfileProvider(
            profiles=cast(
                dict[PublishingDestination, ImageProfile],
                profiles,
            ),
        )


@pytest.mark.parametrize(
    "destination",
    [
        None,
        "",
        "instagram",
        "facebook",
        "wordpress",
        123,
        True,
        [],
        {},
        object(),
    ],
)
def test_image_profile_provider_rejects_invalid_lookup_destination(
    destination: object,
) -> None:
    provider = ImageProfileProvider(
        profiles=DEFAULT_IMAGE_PROFILES,
    )

    with pytest.raises(
        TypeError,
        match="Image profile destination must be a PublishingDestination",
    ):
        provider.profile_for(
            cast(PublishingDestination, destination),
        )


def test_image_profile_provider_accepts_none_configuration() -> None:
    provider = ImageProfileProvider(profiles=None)

    with pytest.raises(
        ValueError,
        match="No image profile configured for: instagram",
    ):
        provider.profile_for(
            PublishingDestination.INSTAGRAM
        )
