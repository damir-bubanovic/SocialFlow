import re
from dataclasses import dataclass
from urllib.parse import urlsplit


_FONT_SIZE_PATTERN = re.compile(
    r"(\d{1,3}(?:\.\d{1,8})?)(pt|px)",
    re.IGNORECASE,
)

_COLOR_PATTERN = re.compile(
    r"#(?:[0-9a-f]{3}|[0-9a-f]{6})",
    re.IGNORECASE,
)

_FONT_WEIGHTS = {
    "normal": 400,
    "bold": 700,
    **{
        str(weight): weight
        for weight in range(100, 1000, 100)
    },
}

_ALIGNMENTS = frozenset({
    "left",
    "center",
    "right",
    "justify",
})


@dataclass(frozen=True, slots=True)
class RichTextFormatting:
    """Represent validated rich-text formatting properties."""

    font_families: tuple[str, ...] | None = None
    font_size: str | None = None
    font_weight: int | None = None
    italic: bool | None = None
    underline: bool | None = None
    strikethrough: bool | None = None
    text_color: str | None = None
    background_color: str | None = None
    alignment: str | None = None


def _parse_font_families(
    value: str,
) -> tuple[str, ...] | None:
    families = []

    for item in value.split(","):
        family = item.strip()

        if not family:
            return None

        if family.startswith(("'", '"')):
            if len(family) < 2 or family[-1] != family[0]:
                return None

            family = family[1:-1].strip()

        if not family or len(family) > 128:
            return None

        if not all(
            character.isalnum()
            or character in " -_."
            for character in family
        ):
            return None

        families.append(family)

    return tuple(families) if families else None


def _parse_font_size(value: str) -> str | None:
    match = _FONT_SIZE_PATTERN.fullmatch(value)

    if match is None:
        return None

    size = float(match.group(1))
    unit = match.group(2).lower()

    maximum = 192.0 if unit == "pt" else 256.0

    if not 1.0 <= size <= maximum:
        return None

    return f"{size:g}{unit}"


def _parse_color(value: str) -> str | None:
    if _COLOR_PATTERN.fullmatch(value) is None:
        return None

    color = value.lower()

    if len(color) == 4:
        color = "#" + "".join(
            character * 2
            for character in color[1:]
        )

    return color


def _parse_alignment(value: str) -> str | None:
    alignment = value.strip().lower()

    return (
        alignment
        if alignment in _ALIGNMENTS
        else None
    )


def parse_rich_text_formatting(
    style: str,
    *,
    align: str | None = None,
) -> RichTextFormatting:
    """Extract supported and validated formatting properties."""
    properties: dict[str, str] = {}

    for declaration in style.split(";"):
        name, separator, value = declaration.partition(":")

        if not separator:
            continue

        properties[name.strip().lower()] = value.strip()

    font_style = properties.get(
        "font-style", ""
    ).lower()

    italic = {
        "normal": False,
        "italic": True,
        "oblique": True,
    }.get(font_style)

    decoration = properties.get(
        "text-decoration", ""
    ).lower().split()

    underline = None
    strikethrough = None

    if decoration == ["none"]:
        underline = False
        strikethrough = False

    elif decoration and all(
        item in ("underline", "line-through")
        for item in decoration
    ):
        underline = "underline" in decoration
        strikethrough = "line-through" in decoration

    alignment = _parse_alignment(
        properties.get("text-align", "")
    )

    if alignment is None and align is not None:
        alignment = _parse_alignment(align)

    return RichTextFormatting(
        font_families=_parse_font_families(
            properties.get("font-family", "")
        ),
        font_size=_parse_font_size(
            properties.get("font-size", "")
        ),
        font_weight=_FONT_WEIGHTS.get(
            properties.get("font-weight", "").lower()
        ),
        italic=italic,
        underline=underline,
        strikethrough=strikethrough,
        text_color=_parse_color(
            properties.get("color", "")
        ),
        background_color=_parse_color(
            properties.get("background-color", "")
        ),
        alignment=alignment,
    )


def validate_rich_text_link(
    value: str,
) -> str | None:
    """Accept an HTTP or HTTPS hyperlink without credentials."""
    if not value:
        return None

    if any(
        character.isspace()
        or ord(character) < 32
        or ord(character) == 127
        or character in '\\<>"'
        for character in value
    ):
        return None

    if re.search(r"%(?![0-9a-fA-F]{2})", value):
        return None

    try:
        parts = urlsplit(value)

        if parts.scheme.lower() not in ("http", "https"):
            return None

        if not parts.hostname or "@" in parts.netloc:
            return None

        port = parts.port

        if port is not None and not 1 <= port <= 65535:
            return None

    except ValueError:
        return None

    return value