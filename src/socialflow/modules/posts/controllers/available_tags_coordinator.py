from collections.abc import Callable

from PySide6.QtCore import QObject

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.controllers.tag_loading_controller import (
    TagLoadingController,
)
from socialflow.modules.posts.models.tag import Tag
from socialflow.modules.posts.services.create_tag import CreateTag
from socialflow.modules.posts.services.list_tags import ListTags


class AvailableTagsCoordinator(QObject):
    """Coordinate account-specific tags and background retrieval."""

    def __init__(
        self,
        list_tags: ListTags,
        create_tag: CreateTag,
        selected_accounts: Callable[[], tuple[Account, ...]],
        set_available_tags: Callable[[tuple[Tag, ...]], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._selected_accounts = selected_accounts
        self._set_available_tags = set_available_tags
        self._list_tags = list_tags
        self._create_tag = create_tag

        self._tag_loading_controller = TagLoadingController(
            list_tags=list_tags,
            parent=self,
        )
        self._tag_loading_account: Account | None = None
        self._tags_generation = 0
        self._tag_loading_generation: int | None = None
        self._pending_tag_accounts: list[Account] = []
        self._tag_loading_shutting_down = False
        self._loaded_tags_by_account: dict[object, tuple[Tag, ...]] = {}
        self._tag_loading_controller.tags_ready.connect(
            self._on_tags_loaded
        )
        self._tag_loading_controller.finished.connect(
            self._on_tag_loading_finished
        )

    def _on_tags_loaded(self, tags: tuple[Tag, ...]) -> None:
        """Store tags only while the page is active and account selected."""
        if self._tag_loading_shutting_down:
            return

        account = self._tag_loading_account

        if account is None:
            return

        if account not in self._selected_accounts():
            return

        if self._tag_loading_generation != self._tags_generation:
            return

        self._loaded_tags_by_account[account.id] = tags
        self._display_loaded_tags()


    def _display_loaded_tags(self) -> None:
        """Combine selected accounts' tags without duplicates."""
        tags: list[Tag] = []
        seen_tags: set[Tag] = set()

        for account in self._selected_accounts():
            account_tags = self._loaded_tags_by_account.get(
                account.id,
                (),
            )

            for tag in account_tags:
                if tag not in seen_tags:
                    seen_tags.add(tag)
                    tags.append(tag)

        self._set_available_tags(
            tuple(tags)
        )


    def _on_tag_loading_finished(self) -> None:
        """Continue loading queued accounts after thread cleanup."""
        self._tag_loading_account = None
        self._tag_loading_generation = None
        self._start_next_tag_loading()


    def _start_next_tag_loading(self) -> None:
        """Start the next queued account when the controller is idle."""
        if self._tag_loading_shutting_down:
            return
        if self._tag_loading_controller.is_running:
            return

        selected_accounts = self._selected_accounts()

        while self._pending_tag_accounts:
            account = self._pending_tag_accounts.pop(0)

            if account not in selected_accounts:
                continue

            if account.id in self._loaded_tags_by_account:
                continue

            self._tag_loading_account = account
            self._tag_loading_generation = self._tags_generation
            self._tag_loading_controller.start(account)
            return


    def refresh(self) -> None:
        """Load WordPress tags in the background."""
        if self._tag_loading_shutting_down:
            return

        self._tags_generation += 1

        selected_accounts = self._selected_accounts()
        selected_ids = {account.id for account in selected_accounts}

        self._loaded_tags_by_account = {
            account_id: tags
            for account_id, tags in self._loaded_tags_by_account.items()
            if account_id in selected_ids
        }

        self._pending_tag_accounts.clear()

        for account in selected_accounts:
            if account.id in self._loaded_tags_by_account:
                continue

            if account.destination == PublishingDestination.WORDPRESS:
                self._pending_tag_accounts.append(account)
                continue

            self._loaded_tags_by_account[account.id] = (
                self._list_tags.execute(account)
            )

        self._display_loaded_tags()
        self._start_next_tag_loading()


    def create_tag(
            self,
            tag: Tag,
    ) -> None:
        """Create a new tag for every selected account."""
        for account in self._selected_accounts():
            self._create_tag.execute(
                account=account,
                name=tag.name,
            )

            self._loaded_tags_by_account.pop(account.id, None)

        self.refresh()


    def prepare_shutdown(self) -> None:
        """Prevent new requests and discard queued accounts."""
        self._tag_loading_shutting_down = True
        self._pending_tag_accounts.clear()

    def shutdown(self) -> None:
        """Stop background tag retrieval safely."""
        self.prepare_shutdown()
        self._tag_loading_controller.shutdown()
