import json
import re

from socialflow.modules.posts.models.post import Post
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
    validate_rich_text_plain_text,
)
from socialflow.modules.posts.services.rich_text_html_renderer import (
    render_rich_text_block,
)
from socialflow.modules.posts.services.rich_text_inline_renderer import (
    inherit_rich_text_formatting,
    render_rich_text_inline,
)


_HEADING_TAGS = frozenset({
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
})


def _wrap_block(
    name: str,
    content: str,
    attributes: dict[str, str | int | bool] | None = None,
) -> str:
    """Wrap HTML in Gutenberg block delimiters."""
    opening = f"<!-- wp:{name}"

    if attributes:
        encoded = json.dumps(
            attributes,
            separators=(",", ":"),
            ensure_ascii=True,
        )

        opening += f" {encoded}"

    opening += " -->"

    return (
        f"{opening}\n"
        f"{content}\n"
        f"<!-- /wp:{name} -->"
    )


def _render_html_block(
    node: RichTextHtmlNode,
) -> str:
    """Preserve formatting using a Gutenberg Custom HTML block."""
    return _wrap_block(
        "html",
        render_rich_text_block(node),
    )


def _render_text_block(
    node: RichTextHtmlNode,
) -> str:
    formatting = parse_rich_text_formatting(
        node.attributes.get("style", ""),
        align=node.attributes.get("align"),
    )

    if formatting.alignment == "justify":
        return _render_html_block(node)

    content = render_rich_text_inline(
        node.children,
        formatting=formatting,
    )

    if not content:
        content = "<br />"

    attributes: dict[str, str | int | bool] = {}
    classes = []

    if node.tag == "p":
        block_name = "paragraph"

        if formatting.alignment is not None:
            attributes["align"] = formatting.alignment

    else:
        block_name = "heading"
        level = int(node.tag[1:])

        classes.append("wp-block-heading")

        if level != 2:
            attributes["level"] = level

        if formatting.alignment is not None:
            attributes["textAlign"] = formatting.alignment

    if formatting.alignment is not None:
        classes.append(
            f"has-text-align-{formatting.alignment}"
        )

    class_html = ""

    if classes:
        class_html = f' class="{" ".join(classes)}"'

    html = (
        f"<{node.tag}{class_html}>"
        f"{content}"
        f"</{node.tag}>"
    )

    return _wrap_block(
        block_name,
        html,
        attributes,
    )

def _render_native_list_item(
    node: RichTextHtmlNode,
    parent: RichTextFormatting,
) -> str | None:
    """Render a Gutenberg list item when its structure is supported."""
    current = parse_rich_text_formatting(
        node.attributes.get("style", ""),
        align=node.attributes.get("align"),
    )

    if current.alignment is not None:
        return None

    formatting = inherit_rich_text_formatting(
        parent,
        current,
    )

    inline_children: list[RichTextHtmlNode | str] = []
    nested_lists: list[str] = []

    for child in node.children:
        if isinstance(child, RichTextHtmlNode):
            if child.tag in ("ul", "ol"):
                rendered = _render_native_list(
                    child,
                    formatting,
                )

                if rendered is None:
                    return None

                nested_lists.append(rendered)
                continue

            if (
                child.tag in ("p", "div", "li")
                or child.tag in _HEADING_TAGS
            ):
                return None

        if nested_lists:
            if isinstance(child, str) and not child.strip():
                continue

            return None

        inline_children.append(child)

    content = render_rich_text_inline(
        inline_children,
        formatting=formatting,
    )

    if nested_lists:
        content += "\n\n".join(nested_lists)

    if not content:
        content = "<br />"

    return _wrap_block(
        "list-item",
        f"<li>{content}</li>",
    )


def _render_native_list(
    node: RichTextHtmlNode,
    parent: RichTextFormatting,
) -> str | None:
    """Render a native Gutenberg bulleted or numbered list."""
    current = parse_rich_text_formatting(
        node.attributes.get("style", ""),
        align=node.attributes.get("align"),
    )

    if current.alignment is not None:
        return None

    formatting = inherit_rich_text_formatting(
        parent,
        current,
    )

    attributes: dict[str, str | int | bool] = {}
    start_html = ""

    if node.tag == "ol":
        attributes["ordered"] = True

        start = node.attributes.get("start", "")

        if re.fullmatch(r"[1-9][0-9]{0,8}", start):
            attributes["start"] = int(start)
            start_html = f' start="{start}"'

    items = []

    for child in node.children:
        if isinstance(child, str):
            if child.strip():
                return None

            continue

        if child.tag != "li":
            return None

        item = _render_native_list_item(
            child,
            formatting,
        )

        if item is None:
            return None

        items.append(item)

    if not items:
        return None

    content = "\n\n".join(items)

    html = (
        f'<{node.tag} class="wp-block-list"{start_html}>'
        f"{content}"
        f"</{node.tag}>"
    )

    return _wrap_block(
        "list",
        html,
        attributes,
    )

def _render_document_block(
    node: RichTextHtmlNode,
) -> str:
    if node.tag == "p" or node.tag in _HEADING_TAGS:
        return _render_text_block(node)

    if node.tag in ("ul", "ol"):
        rendered = _render_native_list(
            node,
            RichTextFormatting(),
        )

        if rendered is not None:
            return rendered

        return _render_html_block(node)

    if node.tag == "div":
        return _render_html_block(node)

    raise ValueError(
        "Unsupported WordPress rich-text block."
    )


def render_wordpress_rich_text(
    document: RichTextDocument,
) -> str:
    """Convert an internal document into Gutenberg block markup."""
    root = parse_rich_text_html(document)

    blocks = []

    for child in root.children:
        if isinstance(child, str):
            if child.strip():
                raise ValueError(
                    "WordPress rich text requires block elements."
                )

            continue

        blocks.append(
            _render_document_block(child)
        )

    return "\n\n".join(blocks)

def render_wordpress_post_content(
    post: Post,
) -> str:
    """Prepare a post's text content for WordPress."""
    if post.rich_text is None:
        return post.text

    validate_rich_text_plain_text(
        post.rich_text
    )

    return render_wordpress_rich_text(
        post.rich_text
    )