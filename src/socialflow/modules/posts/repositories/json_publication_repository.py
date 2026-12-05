import json
import logging
import os
import tempfile
from pathlib import Path
from threading import RLock
from uuid import UUID, uuid4

from socialflow.modules.posts.repositories.publication_repository import (
    PublicationRepository,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.services.publication_image_inspector import (
    PublicationImageInspector,
)
from socialflow.modules.posts.repositories.publication_serializer import (
    PublicationSerializer,
)
from socialflow.modules.posts.repositories.publication_image_storage import (
    PublicationImageStorage,
)
from socialflow.modules.accounts.repositories.account_repository import AccountRepository


logger = logging.getLogger(__name__)


class JsonPublicationRepository(PublicationRepository):
    """Store publication history in a JSON file."""

    def __init__(
            self,
            file_path: Path,
            image_storage: PublicationImageStorage | None = None,
            account_repository: AccountRepository | None = None,
    ) -> None:
        self._file_path = file_path
        self._image_storage = image_storage or PublicationImageStorage(
            file_path.parent / "publication_images"
        )
        self._account_repository = account_repository
        self._lock = RLock()

    def add(self, publication: Publication) -> None:
        """Store a unique publication and roll back images on failure."""
        with self._lock:
            self._add_locked(publication)

    def _add_locked(self, publication: Publication) -> None:
        """Store a publication while holding the repository lock."""
        existing_publications = self._load()

        if any(
                existing.id == publication.id
                for existing in existing_publications
        ):
            raise ValueError("Duplicate publication ID.")

        if self._file_path.exists():
            with self._file_path.open(
                "r",
                encoding="utf-8",
            ) as file:
                data = json.load(file)
        else:
            data = []

        stored_images = []
        owned_images = []
        persistence_started = False

        try:
            for image in publication.post.images:
                stored_image, identity = (
                    self._image_storage.store_owned(image)
                )

                owned_images.append((stored_image, identity))
                stored_images.append(stored_image)

            stored_post = Post(
                text=publication.post.text,
                language=publication.post.language,
                images=tuple(stored_images),
                tags=publication.post.tags,
                title=publication.post.title,
                category_ids=publication.post.category_ids,
            )

            stored_publication = Publication(
                id=publication.id,
                account=publication.account,
                post=stored_post,
                published_at=publication.published_at,
            )

            data.append(
                PublicationSerializer.to_dict(stored_publication)
            )

            persistence_started = True
            self._write_data(data)

        except BaseException:
            if (
                persistence_started
                and not self._can_roll_back_publication(publication.id)
            ):
                raise

            for stored_image, identity in owned_images:
                # noinspection PyBroadException
                try:
                    self._image_storage.rollback(
                        stored_image,
                        identity,
                    )
                except BaseException:
                    logger.warning(
                        "Could not roll back publication image: %s",
                        stored_image.path,
                        exc_info=True,
                    )

            raise

    def _can_roll_back_publication(
            self,
            publication_id: PublicationId,
    ) -> bool:
        """Allow rollback only when persistence is confirmed absent."""
        # noinspection PyBroadException
        try:
            try:
                file = self._file_path.open(
                    "r",
                    encoding="utf-8",
                )
            except FileNotFoundError:
                return True

            with file:
                records = json.load(file)

            if not isinstance(records, list):
                raise ValueError("Invalid publication history.")

            publication_ids: set[UUID] = set()

            for record in records:
                if not isinstance(record, dict):
                    raise ValueError("Invalid publication record.")

                record_id = record.get("id")

                if not isinstance(record_id, str):
                    raise ValueError("Invalid publication ID.")

                parsed_id = UUID(record_id)

                if parsed_id in publication_ids:
                    raise ValueError("Duplicate publication ID.")

                publication_ids.add(parsed_id)

            return publication_id.value not in publication_ids

        except BaseException:
            logger.warning(
                "Could not verify publication persistence state: %s",
                publication_id,
                exc_info=True,
            )

            return False

    def recent_for_account(
            self,
            account: Account,
            limit: int = 5,
    ) -> tuple[Publication, ...]:
        """Return the most recent publications for an account."""
        if limit < 0:
            raise ValueError("History limit must not be negative.")

        publications = (
                publication
                for publication in self._load()
                if self._matches_account(
                publication.account,
                account,
            )
        )

        ordered = sorted(
            publications,
            key=lambda publication: publication.published_at,
            reverse=True,
        )

        return tuple(ordered[:limit])

    def missing_images_for_publication(
        self,
        publication_id: PublicationId,
    ) -> tuple[Path, ...]:
        """Find missing images using the original stored JSON paths."""
        with self._lock:
            return self._missing_images_locked(publication_id)

    def _missing_images_locked(
        self,
        publication_id: PublicationId,
    ) -> tuple[Path, ...]:
        """Inspect stored image paths while holding the repository lock."""
        if not self._file_path.exists():
            return ()

        # Ensure legacy publication IDs have been migrated.
        self._load()

        with self._file_path.open(
            "r",
            encoding="utf-8",
        ) as file:
            records = json.load(file)

        for record in records:
            if record.get("id") != str(publication_id.value):
                continue

            image_paths = tuple(
                Path(path)
                for path in record.get("post", {}).get("images", [])
            )

            return PublicationImageInspector.missing_images(
                image_paths
            )

        return ()

    def migrate_legacy_records(self) -> None:
        """Migrate legacy publication records before account editing."""
        self._load()

    def _load(self) -> tuple[Publication, ...]:
        """Load publications from disk and migrate legacy records."""
        with self._lock:
            return self._load_locked()

    def _load_locked(self) -> tuple[Publication, ...]:
        """Load and migrate records while holding the repository lock."""
        if not self._file_path.exists():
            return ()

        with self._file_path.open(
                "r",
                encoding="utf-8",
        ) as file:
            data = json.load(file)

        if not isinstance(data, list):
            raise ValueError("Invalid publication history.")

        for item in data:
            if not isinstance(item, dict):
                raise ValueError("Invalid publication record.")

            account_data = item.get("account")

            if not isinstance(account_data, dict):
                raise ValueError("Invalid publication account.")

            self._validate_account_data(account_data)

            post_data = item.get("post")

            if not isinstance(post_data, dict):
                raise ValueError("Invalid publication post.")

            self._validate_post_data(post_data)

            if not isinstance(item.get("published_at"), str):
                raise ValueError("Invalid publication timestamp.")

            if "id" in item:
                record_id = item["id"]

                if not isinstance(record_id, str):
                    raise ValueError("Invalid publication ID.")

                UUID(record_id)

        migration_required = False

        accounts_by_identity = {}
        ambiguous_identities = set()

        if self._account_repository is not None:
            for account in self._account_repository.all():
                account_key = (
                    account.name,
                    account.destination.value,
                )

                if account_key in accounts_by_identity:
                    ambiguous_identities.add(account_key)
                else:
                    accounts_by_identity[account_key] = account

            for account_key in ambiguous_identities:
                del accounts_by_identity[account_key]

        for item in data:
            if "id" not in item:
                item["id"] = str(uuid4())
                migration_required = True

            account_data = item["account"]

            if "id" not in account_data:
                account_key = (
                    account_data["name"],
                    account_data["destination"],
                )

                matching_account = accounts_by_identity.get(account_key)

                if matching_account is not None:
                    account_data["id"] = str(matching_account.id)
                    migration_required = True

        publications = tuple(
            PublicationSerializer.from_dict(item)
            for item in data
        )

        publication_ids: set[PublicationId] = set()

        for publication in publications:
            if publication.id in publication_ids:
                raise ValueError("Duplicate publication ID.")

            publication_ids.add(publication.id)

        if migration_required:
            self._write_data(data)

        return publications

    @staticmethod
    def _validate_account_data(data: dict) -> None:
        """Validate stored publication account fields."""
        if not isinstance(data.get("name"), str):
            raise ValueError("Invalid publication account name.")

        if not isinstance(data.get("destination"), str):
            raise ValueError("Invalid publication account destination.")

        account_id = data.get("id")

        if account_id is not None:
            if not isinstance(account_id, str):
                raise ValueError("Invalid publication account ID.")

            UUID(account_id)

    @staticmethod
    def _validate_post_data(data: dict) -> None:
        """Validate stored publication post fields."""
        if not isinstance(data.get("text"), str):
            raise ValueError("Invalid publication post text.")

        if not isinstance(data.get("language"), str):
            raise ValueError("Invalid publication post language.")

        if not isinstance(data.get("title", ""), str):
            raise ValueError("Invalid publication post title.")

        category_ids = data.get("category_ids", [])

        if not isinstance(category_ids, list) or any(
                type(category_id) is not int
                for category_id in category_ids
        ):
            raise ValueError("Invalid publication post category IDs.")

        tags = data.get("tags", [])

        if not isinstance(tags, list) or any(
                not isinstance(tag, str)
                for tag in tags
        ):
            raise ValueError("Invalid publication post tags.")

        images = data.get("images", [])

        if not isinstance(images, list) or any(
                not isinstance(path, str)
                for path in images
        ):
            raise ValueError("Invalid publication post images.")

    def _save(self, publications: list[Publication]) -> None:
        """Serialize and atomically save publication history."""
        with self._lock:
            data = [
                PublicationSerializer.to_dict(publication)
                for publication in publications
            ]

            self._write_data(data)

    def _write_data(self, data: list[dict]) -> None:
        """Atomically write JSON without changing its records."""
        self._file_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._file_path.parent,
                prefix=".publications_",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)

                json.dump(
                    data,
                    temporary_file,
                    ensure_ascii=False,
                    indent=2,
                )

                temporary_file.flush()
                os.fsync(temporary_file.fileno())

                os.replace(temporary_path, self._file_path)
                temporary_path = None

        finally:
            if temporary_path is not None:
                # noinspection PyBroadException
                try:
                    temporary_path.unlink(missing_ok=True)
                except BaseException:
                    logger.warning(
                        "Could not remove publication temporary file: %s",
                        temporary_path,
                        exc_info=True,
                    )