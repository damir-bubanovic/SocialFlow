"""Present accepted account verification outcomes."""

from collections.abc import Callable

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.models.connection_result import (
    ConnectionResult,
)
from socialflow.modules.accounts.models.connection_status import (
    ConnectionStatus,
)
from socialflow.modules.accounts.views.account_status import AccountStatus


class VerificationFeedbackPresenter:
    """Present safe verification feedback and notifications."""

    def __init__(
        self,
        *,
        account_status: AccountStatus,
        notify: Callable[[Notification], None],
        account_exists: Callable[[PublishingDestination], bool],
        credential_revision_matches: Callable[[], bool],
        account_is_selected: Callable[[], bool],
        account_list: AccountList,
        credential_key: Callable[[Account], str | None],
        read_credential_revision: Callable[[str], int | None],
        credential_tracking_enabled: Callable[[], bool],
        active_credential_context: Callable[
            [], tuple[str | None, int | None]
        ],
    ) -> None:
        self.account_status = account_status
        self._notify = notify
        self.active_verification_account_exists = account_exists
        self._active_credential_revision_matches = credential_revision_matches
        self.active_verification_account_is_selected = account_is_selected
        self.account_list = account_list
        self._credential_key = credential_key
        self._read_credential_revision = read_credential_revision
        self._credential_tracking_enabled = credential_tracking_enabled
        self._active_credential_context = active_credential_context

    def present_result(
        self,
        destination: PublishingDestination,
        provider_name: str,
        result: ConnectionResult,
    ) -> None:
        """Present an accepted verification result."""
        if not self.active_verification_account_exists(
                destination
        ):
            return

        # Revalidate the credential at outcome acceptance.
        if not self._active_credential_revision_matches():
            return

        connected = result.is_connected

        failure_message = (
            f"The {provider_name} account connection could not be verified."
        )

        if (
                destination is PublishingDestination.FACEBOOK
                and result.status is ConnectionStatus.INVALID_CREDENTIALS
        ):
            failure_message = (
                "Facebook Page access token is missing, expired or invalid, "
                "or the required permissions are unavailable. "
                "In Accounts, use a fresh user access token to discover "
                "and select the Page, then save changes."
            )

        elif (
                destination is PublishingDestination.INSTAGRAM
                and result.status is ConnectionStatus.INVALID_CREDENTIALS
        ):
            failure_message = (
                "Instagram access token is missing, expired or invalid, "
                "or the required permissions are unavailable. "
                "In Accounts, enter a valid Instagram access token "
                "obtained through Facebook Login, save changes "
                "and verify again."
            )

        if (
            self.active_verification_account_is_selected()
            and self._active_credential_revision_matches()
        ):
            self._present_verification_feedback(
                self.account_status.show_connection_result,
                ConnectionResult(
                    status=result.status,
                    message=(
                        f"The {provider_name} account connection is working."
                        if connected
                        else failure_message
                    ),
                )
            )

        self._notify(
            Notification(
                severity=(
                    NotificationSeverity.SUCCESS
                    if connected
                    else NotificationSeverity.ERROR
                ),
                title=(
                    f"{provider_name} connection verified"
                    if connected
                    else f"{provider_name} verification failed"
                ),
                message=(
                    f"The {provider_name} account connection was successfully verified."
                    if connected
                    else failure_message
                ),
                source="accounts",
            )
        )

    def present_error(
        self,
        destination: PublishingDestination,
        provider_name: str,
    ) -> None:
        """Present an accepted verification error."""
        if not self.active_verification_account_exists(
                destination
        ):
            return

        # Revalidate the credential at outcome acceptance.
        if not self._active_credential_revision_matches():
            return

        if (
            self.active_verification_account_is_selected()
            and self._active_credential_revision_matches()
        ):
            self._present_verification_feedback(
                self.account_status.show_connection_error,
                "An unexpected error occurred while verifying "
                f"the {provider_name} account connection."
            )

        self._notify(
            Notification(
                severity=NotificationSeverity.ERROR,
                title=f"{provider_name} verification error",
                message=(
                    "An unexpected error occurred while verifying "
                    f"the {provider_name} account connection."
                ),
                source="accounts",
            )
        )

    def credential_revision_changed(
        self,
        key: str,
        _revision: int,
    ) -> None:
        """Reconcile displayed feedback after a credential mutation."""
        context = self.account_status.verification_context

        if context is None:
            return

        if context.credential_key != key:
            return

        # Queued events may arrive late or out of order.
        # The authoritative revision determines validity.
        current_revision = self._read_credential_revision(key)

        if current_revision == context.credential_revision:
            return

        # Invalidate only the captured presentation. A newer
        # presentation may have replaced it during revision lookup.
        self.account_status.invalidate_verification_context(
            context.presentation_id,
        )

    def reconcile_selection(self) -> None:
        """Invalidate verification feedback for an unselected account."""
        context = self.account_status.verification_context

        if context is None:
            return

        selected_items = self.account_list.selectedItems()

        if selected_items:
            account = self.account_list.selected_account()

            if (
                account is not None
                and self.account_list.currentItem() in selected_items
                and self._credential_key(account)
                == context.credential_key
            ):
                return

        self.account_status.invalidate_verification_context(
            context.presentation_id,
        )

    def _present_verification_feedback(
        self,
        present: Callable[[ConnectionResult | str], None],
        feedback: ConnectionResult | str,
    ) -> None:
        """Present feedback and bind its original credential context."""
        credential_key, credential_revision = (
            self._active_credential_context()
        )

        expected_generation = (
            self.account_status.presentation_generation + 1
        )

        present(feedback)

        if (
            not self._credential_tracking_enabled()
            or credential_key is None
            or credential_revision is None
        ):
            return

        presentation_id = (
            self.account_status.bind_verification_context(
                credential_key,
                credential_revision,
                expected_generation=expected_generation,
            )
        )

        if presentation_id is None:
            # A newer presentation owns the displayed feedback.
            return

        # Selection may have changed while the widget was
        # presenting feedback, before ownership was bound.
        self.reconcile_selection()

        # Reconcile the displayed feedback with the original
        # credential revision after the widget callback returns.
        if (
            self._read_credential_revision(credential_key)
            != credential_revision
        ):
            self.account_status.invalidate_verification_context(
                presentation_id,
            )

    def present_feedback(
        self,
        present: Callable[[ConnectionResult | str], None],
        feedback: ConnectionResult | str,
    ) -> None:
        """Present feedback with its original credential context."""
        self._present_verification_feedback(present, feedback)
