from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RichTextDocument:
    """Store an internal rich-text editor document."""

    plain_text: str
    html: str
    format_version: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.plain_text, str):
            raise ValueError(
                "Rich-text plain text must be a string."
            )

        if not isinstance(self.html, str) or not self.html.strip():
            raise ValueError(
                "Rich-text HTML must be a non-empty string."
            )

        if (
            type(self.format_version) is not int
            or self.format_version != 1
        ):
            raise ValueError(
                "Unsupported rich-text format version."
            )