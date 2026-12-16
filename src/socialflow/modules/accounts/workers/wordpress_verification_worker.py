import logging

from socialflow.modules.accounts.workers.base_verification_worker import (
    BaseVerificationWorker,
)


logger = logging.getLogger(__name__)


class WordPressVerificationWorker(BaseVerificationWorker):
    """Run WordPress connection verification outside the UI thread."""

    _provider_name = "WordPress"
    _unexpected_errors = (Exception,)

    def _get_logger(self) -> logging.Logger:
        """Return the provider-specific logger."""
        return logger
