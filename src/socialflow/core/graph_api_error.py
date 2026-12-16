from dataclasses import dataclass, field


@dataclass(slots=True)
class GraphApiError(Exception):
    """A structured failure returned by a Graph API."""

    _provider_name = "Graph"

    message: str = field(repr=False)
    status_code: int | None = None
    code: int | None = None
    subcode: int | None = None
    is_transient: bool = False
    error_type: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError(
                f"{self._provider_name} API error message must be non-empty."
            )

        for field_name in ("status_code", "code", "subcode"):
            value = getattr(self, field_name)
            if value is not None and type(value) is not int:
                raise ValueError(
                    f"{self._provider_name} API {field_name} must be an integer."
                )

        if type(self.is_transient) is not bool:
            raise ValueError(
                f"{self._provider_name} API is_transient must be a boolean."
            )

        if (
            self.error_type is not None
            and not isinstance(self.error_type, str)
        ):
            raise ValueError(
                f"{self._provider_name} API error type must be a string or None."
            )

        self.message = self.message.strip()

    def __str__(self) -> str:
        """Return a safe, concise error description."""
        parts = [f"{self._provider_name} API request failed"]

        if self.status_code is not None:
            parts.append(f"HTTP {self.status_code}")

        if self.code is not None:
            parts.append(f"code {self.code}")

        if self.subcode is not None:
            parts.append(f"subcode {self.subcode}")

        return " (" + ", ".join(parts) + ")."
