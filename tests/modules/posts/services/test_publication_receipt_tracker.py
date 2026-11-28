
from uuid import UUID

import pytest

from socialflow.modules.accounts.models.account_id import AccountId
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.posts.services import (
    publication_receipt_tracker as tracker_module,
)


FIRST_ACCOUNT_ID = AccountId(
    UUID("12345678-1234-5678-1234-567812345678")
)

SECOND_ACCOUNT_ID = AccountId(
    UUID("87654321-4321-8765-4321-876543218765")
)


def make_receipt(
    account_id: AccountId = FIRST_ACCOUNT_ID,
    page_id: str = "123456789",
    photo_id: str = "987654321",
) -> FacebookPhotoPublicationReceipt:
    return FacebookPhotoPublicationReceipt(
        account_id=account_id,
        page_id=page_id,
        photo_id=photo_id,
    )


def test_tracker_returns_recorded_facebook_receipt() -> None:
    tracker = tracker_module.PublicationReceiptTracker()
    receipt = make_receipt()

    tracker.record_facebook_receipt(receipt)

    assert tracker.get_facebook_receipt(
        FIRST_ACCOUNT_ID,
    ) is receipt


def test_tracker_returns_none_for_missing_receipt() -> None:
    tracker = tracker_module.PublicationReceiptTracker()

    assert tracker.get_facebook_receipt(
        FIRST_ACCOUNT_ID,
    ) is None


def test_tracker_does_not_return_receipt_for_unrelated_account() -> None:
    tracker = tracker_module.PublicationReceiptTracker()

    tracker.record_facebook_receipt(make_receipt())

    assert tracker.get_facebook_receipt(
        SECOND_ACCOUNT_ID,
    ) is None


def test_tracker_preserves_receipts_for_different_accounts() -> None:
    tracker = tracker_module.PublicationReceiptTracker()

    first_receipt = make_receipt()

    second_receipt = make_receipt(
        account_id=SECOND_ACCOUNT_ID,
        page_id="222222222",
        photo_id="333333333",
    )

    tracker.record_facebook_receipt(first_receipt)
    tracker.record_facebook_receipt(second_receipt)

    assert tracker.get_facebook_receipt(
        FIRST_ACCOUNT_ID,
    ) is first_receipt

    assert tracker.get_facebook_receipt(
        SECOND_ACCOUNT_ID,
    ) is second_receipt


def test_tracker_rejects_duplicate_account_receipt() -> None:
    tracker = tracker_module.PublicationReceiptTracker()

    first_receipt = make_receipt()
    second_receipt = make_receipt(
        photo_id="444444444",
    )

    tracker.record_facebook_receipt(first_receipt)

    with pytest.raises(
        ValueError,
        match="already recorded",
    ):
        tracker.record_facebook_receipt(second_receipt)

    assert tracker.get_facebook_receipt(
        FIRST_ACCOUNT_ID,
    ) is first_receipt


def test_tracker_instances_are_isolated() -> None:
    first_tracker = tracker_module.PublicationReceiptTracker()
    second_tracker = tracker_module.PublicationReceiptTracker()

    receipt = make_receipt()

    first_tracker.record_facebook_receipt(receipt)

    assert first_tracker.get_facebook_receipt(
        FIRST_ACCOUNT_ID,
    ) is receipt

    assert second_tracker.get_facebook_receipt(
        FIRST_ACCOUNT_ID,
    ) is None
