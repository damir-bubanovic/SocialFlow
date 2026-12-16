"""Shared remote posts panel editing test helpers."""

from datetime import datetime, timezone
from socialflow.modules.posts.models.remote_post import RemotePost
from socialflow.core.destination import (
    PublishingDestination,
)


def make_post(
    remote_id="123",
    content="Original content",
):
    return RemotePost(
        remote_id=remote_id,
        destination=PublishingDestination.WORDPRESS,
        content=content,
        published_at=datetime(
            2026, 10, 15, tzinfo=timezone.utc
        ),
        status="publish",
    )


def make_post_with_featured_image(
    remote_id="123",
    featured_media_id=456,
    tag_ids=(12, 34),
):
    return RemotePost(
        remote_id=remote_id,
        destination=PublishingDestination.WORDPRESS,
        content="Original content čćžšđ",
        published_at=datetime(
            2026, 10, 15, tzinfo=timezone.utc
        ),
        status="publish",
        tag_ids=tag_ids,
        featured_media_id=featured_media_id,
    )
