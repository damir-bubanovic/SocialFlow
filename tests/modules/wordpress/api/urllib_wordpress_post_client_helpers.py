"""Shared WordPress HTTP post client test helpers."""

from unittest.mock import (
    Mock,
)


def make_response(status=201):
    response = Mock()
    response.status = status
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    return response
