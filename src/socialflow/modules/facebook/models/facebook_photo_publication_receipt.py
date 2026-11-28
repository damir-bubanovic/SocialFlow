
"""Receipt for a successfully published Facebook Page photo."""

from dataclasses import dataclass

from socialflow.modules.accounts.models.account_id import AccountId


@dataclass(frozen=True, slots=True)
class FacebookPhotoPublicationReceipt:
    """Identify a published Facebook photo without storing credentials."""

    account_id: AccountId
    page_id: str
    photo_id: str
