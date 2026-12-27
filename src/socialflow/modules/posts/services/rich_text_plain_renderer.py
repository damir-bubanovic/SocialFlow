import re

from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.rich_text_formatting import (
    validate_rich_text_link,
)
from socialflow.modules.posts.services.rich_text_html_parser import (
    RichTextHtmlNode,
    parse_rich_text_html,
    validate_rich_text_plain_text,
)


_LIST_TAGS = frozenset({"ul", "ol"})

_BLOCK_TAGS = frozenset({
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


def _requires_projection(
    node: RichTextHtmlNode,
) -> bool:
    if node.tag in _LIST_TAGS:
        return True

    if node.tag == "a":
        if validate_rich_text_link(
            node.attributes.get("href", "")
        ) is not None:
            return True

    return any(
        _requires_projection(child)
        for child in node.children
        if isinstance(child, RichTextHtmlNode)
    )


def _normalize_text(value: str) -> str:
    return (
        value.replace("\u00a0", " ")
        .replace("\u2028", "\n")
        .replace("\u2029", "\n")
    )


def _render_inline(
    children: list[RichTextHtmlNode | str],
    *,
    inside_link: bool = False,
) -> str:
    parts = []

    for child in children:
        if isinstance(child, str):
            parts.append(
                _normalize_text(child)
            )
            continue

        if child.tag in _BLOCK_TAGS or child.tag == "li":
            raise ValueError(
                "Invalid inline rich-text structure."
            )

        if child.tag == "br":
            parts.append("\n")
            continue

        href = None

        if child.tag == "a" and not inside_link:
            href = validate_rich_text_link(
                child.attributes.get("href", "")
            )

        content = _render_inline(
            child.children,
            inside_link=inside_link or href is not None,
        )

        if (
            href is not None
            and content.strip()
            and content.strip() != href
        ):
            content += f" ({href})"

        parts.append(content)

    return "".join(parts)


def _render_mixed_children(
    children: list[RichTextHtmlNode | str],
) -> list[str]:
    """Render inline text and nested block elements in order."""
    lines: list[str] = []
    inline_children: list[RichTextHtmlNode | str] = []

    has_blocks = any(
        isinstance(child, RichTextHtmlNode)
        and child.tag in _BLOCK_TAGS
        for child in children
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
            content = _render_inline(inline_children)

            lines.extend(
                content.split("\n")
            )

        inline_children.clear()

    for child in children:
        if (
            isinstance(child, RichTextHtmlNode)
            and child.tag in _BLOCK_TAGS
        ):
            flush_inline()

            lines.extend(
                _render_block(child)
            )
        else:
            inline_children.append(child)

    flush_inline()

    return lines


def _render_list(
    node: RichTextHtmlNode,
) -> list[str]:
    lines: list[str] = []
    number = 1

    if node.tag == "ol":
        start = node.attributes.get("start", "")

        if re.fullmatch(r"[1-9][0-9]{0,8}", start):
            number = int(start)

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

        marker = (
            f"{number}. "
            if node.tag == "ol"
            else "• "
        )

        item_lines = _render_mixed_children(
            child.children
        )

        first_child = next(
            (
                item
                for item in child.children
                if not (
                    isinstance(item, str)
                    and not item.strip()
                )
            ),
            None,
        )

        if (
            isinstance(first_child, RichTextHtmlNode)
            and first_child.tag in _LIST_TAGS
        ):
            item_lines.insert(0, "")

        if not item_lines:
            item_lines = [""]

        first_line = item_lines[0]

        lines.append(
            f"{marker}{first_line}"
            if first_line
            else marker.rstrip()
        )

        continuation_indent = " " * len(marker)

        for continuation in item_lines[1:]:
            lines.append(
                f"{continuation_indent}{continuation}"
                if continuation
                else ""
            )

        number += 1

    return lines


def _render_block(
    node: RichTextHtmlNode,
) -> list[str]:
    if node.tag in _LIST_TAGS:
        return _render_list(node)

    if node.tag == "div":
        return (
            _render_mixed_children(node.children)
            or [""]
        )

    if node.tag not in _BLOCK_TAGS:
        raise ValueError(
            "Unsupported plain-text block."
        )

    content = _render_inline(node.children)

    if (
        len(node.children) == 1
        and isinstance(node.children[0], RichTextHtmlNode)
        and node.children[0].tag == "br"
    ):
        return [""]

    return content.split("\n")


def render_rich_text_plain_text(
    document: RichTextDocument,
) -> str:
    """Convert an internal rich-text document to readable plain text."""
    validate_rich_text_plain_text(document)

    root = parse_rich_text_html(document)

    if not _requires_projection(root):
        return document.plain_text

    lines = _render_mixed_children(
        root.children
    )

    return "\n".join(lines)

def render_post_plain_text(post: Post) -> str:
    """Return platform-compatible plain text for a post."""
    if post.rich_text is None:
        return post.text

    return render_rich_text_plain_text(
        post.rich_text
    )