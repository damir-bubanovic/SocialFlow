import re

from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.rich_text_formatting import (
    RichTextFormatting,
    parse_rich_text_formatting,
)
from socialflow.modules.posts.services.rich_text_html_parser import (
    RichTextHtmlNode,
    parse_rich_text_html,
)
from socialflow.modules.posts.services.rich_text_inline_renderer import (
    inherit_rich_text_formatting,
    render_rich_text_inline,
)


_DOCUMENT_BLOCK_TAGS = frozenset({
    "p",
    "div",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "ul",
    "ol",
})

_BLOCK_TAGS = _DOCUMENT_BLOCK_TAGS | {"li"}

_LIST_TAGS = frozenset({"ul", "ol"})


def _render_list(
    node: RichTextHtmlNode,
    formatting: RichTextFormatting,
) -> str:
    parts = []

    for child in node.children:
        if isinstance(child, str):
            if child.strip():
                raise ValueError(
                    "Unexpected text inside rich-text list."
                )

            continue

        if child.tag != "li":
            raise ValueError(
                "Rich-text lists require list items."
            )

        parts.append(
            _render_block(
                child,
                formatting,
            )
        )

    return "".join(parts)


def _render_mixed_children(
    node: RichTextHtmlNode,
    formatting: RichTextFormatting,
) -> str:
    """Render inline content together with nested blocks."""
    parts: list[str] = []
    inline_children: list[RichTextHtmlNode | str] = []

    has_blocks = any(
        isinstance(child, RichTextHtmlNode)
        and child.tag in _BLOCK_TAGS
        for child in node.children
    )

    def flush_inline() -> None:
        if not inline_children:
            return

        whitespace_only = all(
            isinstance(child, str)
            and not child.strip()
            for child in inline_children
        )

        if not has_blocks or not whitespace_only:
            parts.append(
                render_rich_text_inline(
                    inline_children,
                    formatting=formatting,
                )
            )

        inline_children.clear()

    for child in node.children:
        if (
            isinstance(child, RichTextHtmlNode)
            and child.tag in _BLOCK_TAGS
        ):
            if child.tag == "li":
                raise ValueError(
                    "List items require a parent list."
                )

            flush_inline()

            parts.append(
                _render_block(
                    child,
                    formatting,
                )
            )
        else:
            inline_children.append(child)

    flush_inline()

    return "".join(parts)


def _render_block(
    node: RichTextHtmlNode,
    parent: RichTextFormatting,
) -> str:
    if node.tag not in _BLOCK_TAGS:
        raise ValueError(
            "Unsupported rich-text block element."
        )

    current = parse_rich_text_formatting(
        node.attributes.get("style", ""),
        align=node.attributes.get("align"),
    )

    formatting = inherit_rich_text_formatting(
        parent,
        current,
    )

    attributes = []

    if current.alignment is not None:
        attributes.append(
            f' style="text-align:{current.alignment}"'
        )

    if node.tag == "ol":
        start = node.attributes.get("start", "")

        if re.fullmatch(r"[1-9][0-9]{0,8}", start):
            attributes.append(
                f' start="{start}"'
            )

    if node.tag in _LIST_TAGS:
        content = _render_list(
            node,
            formatting,
        )

    elif node.tag in ("div", "li"):
        content = _render_mixed_children(
            node,
            formatting,
        )

    else:
        content = render_rich_text_inline(
            node.children,
            formatting=formatting,
        )

    if not content and node.tag not in _LIST_TAGS:
        content = "<br />"

    attribute_html = "".join(attributes)

    return (
        f"<{node.tag}{attribute_html}>"
        f"{content}"
        f"</{node.tag}>"
    )


def render_rich_text_block(
    node: RichTextHtmlNode,
) -> str:
    """Render a supported block as semantic HTML."""
    return _render_block(
        node,
        RichTextFormatting(),
    )


def render_rich_text_html(
    document: RichTextDocument,
) -> str:
    """Convert an internal rich-text document to an HTML fragment."""
    root = parse_rich_text_html(document)

    parts = []

    for child in root.children:
        if isinstance(child, str):
            if child.strip():
                raise ValueError(
                    "Rich-text document requires block elements."
                )

            continue

        if child.tag not in _DOCUMENT_BLOCK_TAGS:
            raise ValueError(
                "Unsupported top-level rich-text element."
            )

        parts.append(
            render_rich_text_block(child)
        )

    return "\n".join(parts)