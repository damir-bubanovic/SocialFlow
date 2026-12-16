"""Shared PublishingController test helpers."""

from unittest.mock import Mock
from socialflow.modules.posts.models.publish_request import PublishRequest


def create_request() -> PublishRequest:
    return PublishRequest(post=Mock(), accounts=())
