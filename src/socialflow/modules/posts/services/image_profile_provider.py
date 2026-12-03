from socialflow.modules.posts.services.image_profile import ImageProfile
from socialflow.core.destination import PublishingDestination


class ImageProfileProvider:
    """Provides image processing profiles for publishing destinations."""

    def __init__(
        self,
        profiles: dict[PublishingDestination, ImageProfile] | None = None,
    ) -> None:
        if profiles is not None and not isinstance(profiles, dict):
            raise TypeError(
                "Image profile configuration must be a dictionary."
            )

        configured_profiles = (
            dict(profiles) if profiles is not None else {}
        )

        for destination, profile in configured_profiles.items():
            if not isinstance(destination, PublishingDestination):
                raise TypeError(
                    "Image profile destination must be a PublishingDestination."
                )

            if not isinstance(profile, ImageProfile):
                raise TypeError(
                    "Image profile must be an ImageProfile instance."
                )

        self._profiles = configured_profiles

    def profile_for(
        self,
        destination: PublishingDestination,
    ) -> ImageProfile:
        """Return the image profile configured for a destination."""
        if not isinstance(destination, PublishingDestination):
            raise TypeError(
                "Image profile destination must be a PublishingDestination."
            )

        try:
            return self._profiles[destination]
        except KeyError as error:
            raise ValueError(
                f"No image profile configured for: {destination.value}"
            ) from error
