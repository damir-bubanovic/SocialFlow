from html import escape
import re

from socialflow.modules.posts.services.rich_text_formatting import (
    RichTextFormatting,
    parse_rich_text_formatting,
    validate_rich_text_link,
)
from socialflow.modules.posts.services.rich_text_html_parser import (
    RichTextHtmlNode,
)


_INLINE_TAGS = frozenset({
    "span",
    "a",
    "b",
    "strong",
    "i",
    "em",
    "u",
    "s",
    "strike",
    "del",
    "br",
})

_GENERIC_FONT_FAMILIES = frozenset({
    "serif",
    "sans-serif",
    "monospace",
    "cursive",
    "fantasy",
    "system-ui",
})


def inherit_rich_text_formatting(
    parent: RichTextFormatting,
    current: RichTextFormatting,
) -> RichTextFormatting:
    """Combine explicit formatting with inherited formatting."""
    return RichTextFormatting(
        font_families=(
            current.font_families
            if current.font_families is not None
            else parent.font_families
        ),
        font_size=(
            current.font_size
            if current.font_size is not None
            else parent.font_size
        ),
        font_weight=(
            current.font_weight
            if current.font_weight is not None
            else parent.font_weight
        ),
        italic=(
            current.italic
            if current.italic is not None
            else parent.italic
        ),
        underline=(
            current.underline
            if current.underline is not None
            else parent.underline
        ),
        strikethrough=(
            current.strikethrough
            if current.strikethrough is not None
            else parent.strikethrough
        ),
        text_color=(
            current.text_color
            if current.text_color is not None
            else parent.text_color
        ),
        background_color=(
            current.background_color
            if current.background_color is not None
            else parent.background_color
        ),
        alignment=(
            current.alignment
            if current.alignment is not None
            else parent.alignment
        ),
    )


def _node_formatting(
    node: RichTextHtmlNode,
) -> RichTextFormatting:
    formatting = parse_rich_text_formatting(
        node.attributes.get("style", "")
    )

    defaults = RichTextFormatting(
        font_weight=(
            700 if node.tag in ("b", "strong") else None
        ),
        italic=(
            True if node.tag in ("i", "em") else None
        ),
        underline=(
            True if node.tag == "u" else None
        ),
        strikethrough=(
            True
            if node.tag in ("s", "strike", "del")
            else None
        ),
    )

    return inherit_rich_text_formatting(
        defaults,
        formatting,
    )


def _escape_text(value: str) -> str:
    """Escape text and preserve non-breaking and repeated spaces."""
    escaped = escape(
        value,
        quote=False,
    ).replace("\u00a0", "&nbsp;")

    return re.sub(
        r" {2,}",
        lambda match: "&nbsp;" * len(match.group()),
        escaped,
    )


def _render_text(
    value: str,
    formatting: RichTextFormatting,
) -> str:
    content = _escape_text(value)

    if not content:
        return ""

    styles = []

    if formatting.font_families:
        families = [
            family
            if family.lower() in _GENERIC_FONT_FAMILIES
            else f"'{family}'"
            for family in formatting.font_families
        ]

        styles.append(
            f"font-family:{','.join(families)}"
        )

    if formatting.font_size is not None:
        styles.append(
            f"font-size:{formatting.font_size}"
        )

    if (
        formatting.font_weight is not None
        and formatting.font_weight != 700
    ):
        styles.append(
            f"font-weight:{formatting.font_weight}"
        )

    if formatting.italic is False:
        styles.append("font-style:normal")

    if formatting.text_color is not None:
        styles.append(
            f"color:{formatting.text_color}"
        )

    if formatting.background_color is not None:
        styles.append(
            f"background-color:{formatting.background_color}"
        )

    if formatting.font_weight == 700:
        content = f"<strong>{content}</strong>"

    if formatting.italic is True:
        content = f"<em>{content}</em>"

    if formatting.underline is True:
        content = f"<u>{content}</u>"

    if formatting.strikethrough is True:
        content = f"<s>{content}</s>"

    if styles:
        style = escape(
            ";".join(styles),
            quote=True,
        )

        content = (
            f'<span style="{style}">'
            f"{content}</span>"
        )

    return content


def _render_inline_node(
    node: RichTextHtmlNode,
    parent: RichTextFormatting,
    *,
    inside_link: bool,
) -> str:
    if node.tag not in _INLINE_TAGS:
        raise ValueError(
            "Unsupported inline rich-text element."
        )

    if node.tag == "br":
        return "<br />"

    formatting = inherit_rich_text_formatting(
        parent,
        _node_formatting(node),
    )

    href = None

    if node.tag == "a" and not inside_link:
        href = validate_rich_text_link(
            node.attributes.get("href", "")
        )

    content = _render_children(
        node.children,
        formatting,
        inside_link=inside_link or href is not None,
    )

    if href is not None:
        escaped_href = escape(href, quote=True)

        return (
            f'<a href="{escaped_href}">'
            f"{content}</a>"
        )

    return content


def _render_children(
    children: list[RichTextHtmlNode | str],
    formatting: RichTextFormatting,
    *,
    inside_link: bool,
) -> str:
    parts = []

    for child in children:
        if isinstance(child, str):
            parts.append(
                _render_text(
                    child,
                    formatting,
                )
            )
        else:
            parts.append(
                _render_inline_node(
                    child,
                    formatting,
                    inside_link=inside_link,
                )
            )

    return "".join(parts)


def render_rich_text_inline(
    children: list[RichTextHtmlNode | str],
    *,
    formatting: RichTextFormatting | None = None,
) -> str:
    """Render inline elements using validated formatting."""
    return _render_children(
        children,
        formatting or RichTextFormatting(),
        inside_link=False,
    )