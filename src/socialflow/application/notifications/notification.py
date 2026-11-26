"""Provider-independent application notification model."""

from dataclasses import dataclass
from enum import Enum


class NotificationSeverity(str, Enum):
    """Supported application notification levels."""

    INFO = "info"
    PROGRESS = "progress"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class Notification:
    """A structured notification for any application operation."""

    severity: NotificationSeverity
    title: str
    message: str
    source: str
    technical_details: str | None = None

    def __post_init__(self) -> None:
        """Validate required notification fields."""
        if not isinstance(self.severity, NotificationSeverity):
            raise ValueError("Invalid notification severity.")

        for field_name in ("title", "message", "source"):
            value = getattr(self, field_name)

            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"Notification {field_name} must not be empty."
                )