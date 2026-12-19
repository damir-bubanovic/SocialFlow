from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class DiscoveredInstagramAccount:
    """A discovered Instagram account and its temporary credential."""

    instagram_user_id: str
    username: str
    facebook_page_id: str
    facebook_page_name: str
    access_token: str = field(repr=False, compare=False)

    def __post_init__(self) -> None:
        for field_name in (
            "instagram_user_id",
            "facebook_page_id",
        ):
            value = getattr(self, field_name)

            if (
                not isinstance(value, str)
                or not value.strip().isascii()
                or not value.strip().isdecimal()
            ):
                raise ValueError(
                    "Discovered account IDs must contain ASCII digits only."
                )

            object.__setattr__(
                self,
                field_name,
                value.strip(),
            )

        for field_name in (
            "username",
            "facebook_page_name",
            "access_token",
        ):
            value = getattr(self, field_name)

            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    "Discovered account information is incomplete."
                )

            object.__setattr__(
                self,
                field_name,
                value.strip(),
            )