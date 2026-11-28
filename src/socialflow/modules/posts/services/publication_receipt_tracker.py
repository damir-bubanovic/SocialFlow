
"""Track publication receipts within a single publishing operation."""

from socialflow.modules.accounts.models.account_id import AccountId
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)


class PublicationReceiptTracker:
    """Store publication receipts for the current publishing operation."""

    def __init__(self) -> None:
        self._facebook_receipts: dict[
            AccountId,
            FacebookPhotoPublicationReceipt,
        ] = {}

    def record_facebook_receipt(
        self,
        receipt: FacebookPhotoPublicationReceipt,
    ) -> None:
        """Record a successfully published Facebook photo."""

        if receipt.account_id in self._facebook_receipts:
            raise ValueError(
                "A Facebook photo receipt is already recorded "
                "for this account."
            )

        self._facebook_receipts[receipt.account_id] = receipt

    def get_facebook_receipt(
        self,
        account_id: AccountId,
    ) -> FacebookPhotoPublicationReceipt | None:
        """Return the recorded Facebook photo receipt, if available."""

        return self._facebook_receipts.get(account_id)
