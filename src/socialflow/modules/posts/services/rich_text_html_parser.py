from dataclasses import dataclass, field
from html.parser import HTMLParser

from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)


_SUPPORTED_TAGS = frozenset({
    "p",
    "div",
    "span",
    "br",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "ul",
    "ol",
    "li",
    "a",
    "b",
    "strong",
    "i",
    "em",
    "u",
    "s",
    "strike",
    "del",
})

_SUPPORTED_ATTRIBUTES = frozenset({
    "style",
    "href",
    "align",
    "start",
})

_MAX_NESTING_DEPTH = 64


@dataclass(slots=True)
class RichTextHtmlNode:
    """Represent an internal rich-text HTML element."""

    tag: str
    attributes: dict[str, str] = field(
        default_factory=dict
    )
    children: list["RichTextHtmlNode | str"] = field(
        default_factory=list
    )


class _RichTextBodyParser(HTMLParser):
    """Parse supported HTML elements inside the document body."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)

        self.root = RichTextHtmlNode(tag="body")
        self._stack: list[RichTextHtmlNode] = []

        self.body_seen = False
        self.body_closed = False

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag == "body":
            if self.body_seen:
                raise ValueError(
                    "Multiple rich-text document bodies."
                )

            self.body_seen = True
            self._stack.append(self.root)
            return

        if not self._stack:
            return

        if tag not in _SUPPORTED_TAGS:
            raise ValueError(
                "Unsupported rich-text HTML element."
            )

        if len(self._stack) >= _MAX_NESTING_DEPTH:
            raise ValueError(
                "Rich-text HTML nesting is too deep."
            )

        attributes = {
            name: value
            for name, value in attrs
            if (
                name in _SUPPORTED_ATTRIBUTES
                and value is not None
            )
        }

        node = RichTextHtmlNode(
            tag=tag,
            attributes=attributes,
        )

        self._stack[-1].children.append(node)

        if tag != "br":
            self._stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        if not self._stack:
            return

        if tag == "br":
            return

        if self._stack[-1].tag != tag:
            raise ValueError(
                "Malformed rich-text HTML structure."
            )

        self._stack.pop()

        if tag == "body":
            self.body_closed = True

    def handle_data(self, data: str) -> None:
        if self._stack and data:
            self._stack[-1].children.append(data)


def parse_rich_text_html(
    document: RichTextDocument,
) -> RichTextHtmlNode:
    """Parse an internal document into supported HTML elements."""
    parser = _RichTextBodyParser()

    parser.feed(document.html)
    parser.close()

    if not parser.body_seen or not parser.body_closed:
        raise ValueError(
            "Rich-text HTML requires a complete document body."
        )

    return parser.root

def _collect_visible_text(
    node: RichTextHtmlNode | str,
) -> str:
    """Collect text while respecting paragraph boundaries."""
    if isinstance(node, str):
        return node

    if node.tag == "br":
        return "\n"

    content = "".join(
        _collect_visible_text(child)
        for child in node.children
    )

    if node.tag in (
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
        "li",
    ):
        return f"\n{content}\n"

    return content


def validate_rich_text_plain_text(
    document: RichTextDocument,
) -> None:
    """Ensure HTML and stored plain text contain matching content."""
    root = parse_rich_text_html(document)

    actual = " ".join(
        _collect_visible_text(root).split()
    )

    expected = " ".join(
        document.plain_text.split()
    )

    if actual != expected:
        raise ValueError(
            "Rich-text HTML does not match the stored plain text."
        )