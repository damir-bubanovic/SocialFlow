from socialflow.core.destination import PublishingDestination
from .helpers import FakeCredentialStore, create_page, select_platform, create_instagram_account


def test_create_clears_token_from_form(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    assert page.account_form.instagram_access_token() == ""


def test_update_clears_token_from_form(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )
    page.update_button.click()

    assert page.account_form.instagram_access_token() == ""


def test_switching_to_facebook_does_not_save_instagram_token(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.INSTAGRAM)
    page.account_form.instagram_access_token_input.setText(
        "should-not-be-saved"
    )
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.name_input.setText("Facebook Account")
    page.account_form.add_button.click()

    assert repository.all()[0].destination == (
        PublishingDestination.FACEBOOK
    )
    assert store.secrets == {}