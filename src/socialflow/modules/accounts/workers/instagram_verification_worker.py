import logging

from socialflow.modules.accounts.workers.base_verification_worker import (
    BaseVerificationWorker,
)


logger = logging.getLogger(__name__)


class InstagramVerificationWorker(BaseVerificationWorker):
    """Run Instagram connection verification outside the UI thread."""

    _provider_name = "Instagram"
    _unexpected_errors = (RuntimeError, ValueError, TypeError, OSError)

    def _get_logger(self) -> logging.Logger:
        """Return the provider-specific logger."""
        return logger
