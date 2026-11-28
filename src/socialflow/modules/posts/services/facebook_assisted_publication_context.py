
"""Operation context for Facebook-assisted Instagram publishing."""

from dataclasses import dataclass
from pathlib import Path

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)


@dataclass(frozen=True, slots=True)
class FacebookAssistedPublicationContext:
    """Identify the Facebook photo used for Instagram publishing."""

    facebook_account: Account
    receipt: FacebookPhotoPublicationReceipt
    image_path: Path
