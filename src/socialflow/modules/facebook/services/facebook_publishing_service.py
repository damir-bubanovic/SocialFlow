import json
import logging
from http.client import HTTPException

from socialflow.core.graph_publication_outcome import (
    is_graph_publication_outcome_unknown,
)

from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)
from socialflow.modules.facebook.api.facebook_multipart_encoder import (
    MAX_MULTIPART_SIZE,
)
from socialflow.modules.facebook.services.facebook_image_validator import (
    FacebookImageValidator,
)
from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)
from socialflow.modules.facebook.services.facebook_cdn_url_validator import (
    is_trusted_facebook_cdn_url,
)
from socialflow.modules.facebook.auth.facebook_page_access import (
    require_facebook_page_access,
)


logger = logging.getLogger(__name__)


class FacebookPublishingService:
    """Publish text posts and photos to a Facebook Page."""

    def __init__(
            self,
            client: FacebookGraphClient,
    ) -> None:
        if not isinstance(client, FacebookGraphClient):
            raise ValueError(
                "A Facebook Graph API client is required."
            )

        self._client = client

    def require_page_access(
            self,
            *,
            page_id: str,
            access_token: str,
    ) -> None:
        """Verify access before starting publication."""
        try:
            require_facebook_page_access(
                self._client,
                page_id=page_id,
                access_token=access_token,
            )
        except FacebookApiError as error:
            logger.warning(
                "Facebook diagnostic: GET /me failed. "
                "HTTP=%s, code=%s, subcode=%s",
                error.status_code,
                error.code,
                error.subcode,
            )
            raise

    @staticmethod
    def _is_publication_outcome_unknown(
            error: FacebookApiError,
    ) -> bool:
        return is_graph_publication_outcome_unknown(error)

    @staticmethod
    def _normalize_page_id(page_id: str) -> str:
        """Validate and normalize a Facebook Page ID."""
        if not isinstance(page_id, str) or not page_id.strip():
            raise ValueError("A Facebook Page ID is required.")

        page_id = page_id.strip()

        if not page_id.isascii() or not page_id.isdecimal():
            raise ValueError("Invalid Facebook Page ID.")
        return page_id

    @staticmethod
    def _validate_photo_id(photo_id: str) -> None:
        """Validate an existing Facebook photo ID."""
        if not isinstance(photo_id, str) or not photo_id:
            raise ValueError("A Facebook photo ID is required.")

        if not photo_id.isascii() or not photo_id.isdecimal():
            raise ValueError("Invalid Facebook photo ID.")

    @staticmethod
    def _validate_access_token(access_token: str) -> None:
        """Validate a Facebook Page access token without modifying it."""
        if not isinstance(access_token, str) or not access_token.strip():
            raise ValueError(
                "A Facebook Page access token is required."
            )

    def publish_photo(
        self,
        page_id: str,
        access_token: str,
        attachment: ImageAttachment,
        caption: str = "",
        published: bool = True,
    ) -> str:
        """Publish one Facebook Page photo and return its photo ID."""
        page_id = self._normalize_page_id(page_id)

        self._validate_access_token(access_token)

        if not isinstance(attachment, ImageAttachment):
            raise ValueError("A valid image attachment is required.")


        if not isinstance(caption, str):
            raise ValueError("Facebook photo caption must be a string.")

        if not isinstance(published, bool):
            raise ValueError(
                "Facebook photo published flag must be a boolean."
            )

        path = FacebookImageValidator.validate(attachment)


        # Reject oversized files before reading their contents.
        try:
            if path.stat().st_size > MAX_MULTIPART_SIZE:
                raise ValueError(
                    "Facebook image exceeds the upload size limit."
                )
        except OSError:
            raise ValueError(
                "Facebook image file could not be read."
            ) from None

        # Read once, using a strict upper bound.
        try:
            with path.open("rb") as image_file:
                image_data = image_file.read(MAX_MULTIPART_SIZE + 1)
        except OSError:
            raise ValueError(
                "Facebook image file could not be read."
            ) from None

        if not image_data:
            raise ValueError("Facebook image file must not be empty.")

        if len(image_data) > MAX_MULTIPART_SIZE:
            raise ValueError(
                "Facebook image exceeds the upload size limit."
            )

        # Validate the exact bytes that will be uploaded.
        expected_format = FacebookImageValidator.validate_bytes(
            image_data,
            path.suffix.lower(),
        )


        # Use a safe multipart filename, independent of the local path.
        upload_extension = (
            ".jpg" if expected_format == "JPEG" else ".png"
        )
        upload_filename = f"facebook-photo{upload_extension}"

        # The multipart encoder enforces the final encoded-body limit.
        try:
            response = self._client.post_multipart(
                path=f"{page_id}/photos",
                access_token=access_token,
                fields={
                    "caption": caption,
                    "published": "true" if published else "false",
                },
                filename=upload_filename,
                image_data=image_data,
            )
        except FacebookApiError as error:
            logger.warning(
                "Facebook diagnostic: POST /PAGE_ID/photos failed. "
                "HTTP=%s, code=%s, subcode=%s",
                error.status_code,
                error.code,
                error.subcode,
            )

            if (
                published
                and self._is_publication_outcome_unknown(error)
            ):
                raise PublicationOutcomeUnknownError(
                    "Facebook photo publication could not be confirmed."
                ) from None

            raise
        except HTTPException:
            if published:
                raise PublicationOutcomeUnknownError(
                    "Facebook photo publication could not be confirmed."
                ) from None

            raise

        photo_id = response.get("id")

        if (
                not isinstance(photo_id, str)
                or not photo_id.strip().isascii()
                or not photo_id.strip().isdecimal()
        ):
            if published:
                raise PublicationOutcomeUnknownError(
                    "Facebook did not return a valid photo ID."
                )

            raise ValueError(
                "Facebook did not return a valid photo ID."
            )

        return photo_id.strip()


    def get_photo_image_url(
        self,
        photo_id: str,
        access_token: str,
    ) -> str:
        """Retrieve the largest valid Facebook-hosted photo URL."""

        self._validate_photo_id(photo_id)

        self._validate_access_token(access_token)

        response = self._client.get(
            path=photo_id,
            access_token=access_token,
            params={"fields": "images"},
        )

        images = response.get("images")

        if not isinstance(images, list):
            raise ValueError(
                "Facebook did not return a valid image URL."
            )

        largest_url: str | None = None
        largest_area = 0

        for image in images:
            if not isinstance(image, dict):
                continue

            source = image.get("source")
            width = image.get("width")
            height = image.get("height")

            if not isinstance(source, str):
                continue

            if not is_trusted_facebook_cdn_url(source):
                continue

            if (
                type(width) is not int
                or type(height) is not int
                or width <= 0
                or height <= 0
            ):
                continue

            area = width * height

            if area > largest_area:
                largest_url = source
                largest_area = area

        if largest_url is None:
            raise ValueError(
                "Facebook did not return a valid image URL."
            )

        return largest_url

    def delete_unpublished_photo(
        self,
        photo_id: str,
        access_token: str,
    ) -> None:
        """Delete a Facebook photo uploaded during publishing."""

        self._validate_photo_id(photo_id)

        self._validate_access_token(access_token)

        response = self._client.delete(
            path=photo_id,
            access_token=access_token,
        )

        if response.get("success") is not True:
            raise ValueError(
                "Facebook did not confirm photo deletion."
            )

    def publish_text(
        self,
        page_id: str,
        access_token: str,
        message: str,
    ) -> str:
        """Publish a text post and return its Facebook post ID."""
        page_id = self._normalize_page_id(page_id)

        self._validate_access_token(access_token)

        if not isinstance(message, str) or not message.strip():
            raise ValueError("A non-empty post message is required.")

        try:
            response = self._client.post(
                path=f"{page_id}/feed",
                access_token=access_token,
                params={"message": message},
            )
        except FacebookApiError as error:
            if self._is_publication_outcome_unknown(error):
                raise PublicationOutcomeUnknownError(
                    "Facebook text publication could not be confirmed."
                ) from None

            raise
        except HTTPException:
            raise PublicationOutcomeUnknownError(
                "Facebook text publication could not be confirmed."
            ) from None

        post_id = response.get("id")

        if not isinstance(post_id, str) or not post_id.strip():
            raise PublicationOutcomeUnknownError(
                "Facebook did not return a valid post ID."
            )

        return post_id.strip()


    def publish_multiple_photos(
        self,
        page_id: str,
        access_token: str,
        attachments: tuple[ImageAttachment, ...],
        message: str = "",
    ) -> str:

        """Upload multiple photos and create one Facebook Page post."""

        page_id = self._normalize_page_id(page_id)

        self._validate_access_token(access_token)


        if not isinstance(attachments, tuple) or len(attachments) < 2:
            raise ValueError(
                "At least two Facebook image attachments are required."
            )

        if len(attachments) > 10:
            raise ValueError(
                "A Facebook Page post supports at most 10 photos."
            )

        if any(

            not isinstance(attachment, ImageAttachment)
            for attachment in attachments
        ):
            raise ValueError(
                "All Facebook attachments must be valid images."
            )

        if not isinstance(message, str):
            raise ValueError(
                "Facebook post message must be a string."
            )

        # Validate every attachment before making any HTTP request.
        for attachment in attachments:
            FacebookImageValidator.validate(attachment)



        photo_ids: list[str] = []

        try:
            for attachment in attachments:
                photo_id = self.publish_photo(
                    page_id=page_id,
                    access_token=access_token,
                    attachment=attachment,
                    published=False,
                )
                photo_ids.append(photo_id)
        # noinspection PyBroadException
        except Exception:
            # Best-effort cleanup of confirmed unpublished uploads.
            # Never replace the original publishing exception.
            for photo_id in reversed(photo_ids):
                try:
                    self.delete_unpublished_photo(
                        photo_id=photo_id,
                        access_token=access_token,
                    )
                except (
                        FacebookApiError,
                        ValueError,
                        OSError,
                        RuntimeError,
                    ):
                    # Cleanup is best-effort; preserve the original error.
                    pass
            raise

        # Keep the feed operation outside the cleanup block:
        # its outcome may be uncertain after a network failure.
        return self.publish_photo_album(
            page_id=page_id,
            access_token=access_token,
            message=message,
            photo_ids=tuple(photo_ids),
        )

    def publish_photo_album(
        self,
        page_id: str,
        access_token: str,
        message: str,
        photo_ids: tuple[str, ...],
    ) -> str:
        """Create one Page post from unpublished photo IDs."""

        page_id = self._normalize_page_id(page_id)

        self._validate_access_token(access_token)

        if not isinstance(message, str):
            raise ValueError(
                "Facebook post message must be a string."
            )

        if (
            not isinstance(photo_ids, tuple)
            or len(photo_ids) < 2
        ):
            raise ValueError(
                "At least two Facebook photo IDs are required."
            )

        if len(photo_ids) > 10:
            raise ValueError(
                "A Facebook Page post supports at most 10 photos."
            )

        if any(
            not isinstance(photo_id, str)
            or not photo_id
            or not photo_id.isascii()
            or not photo_id.isdecimal()
            for photo_id in photo_ids
        ):
            raise ValueError("Invalid Facebook photo ID.")

        if len(set(photo_ids)) != len(photo_ids):
            raise ValueError("Duplicate Facebook photo IDs.")

        params = {"message": message}

        for index, photo_id in enumerate(photo_ids):
            params[f"attached_media[{index}]"] = json.dumps(
                {"media_fbid": photo_id},
                separators=(",", ":"),
            )

        try:
            response = self._client.post(
                path=f"{page_id}/feed",
                access_token=access_token,
                params=params,
            )
        except FacebookApiError as error:
            if self._is_publication_outcome_unknown(error):
                raise PublicationOutcomeUnknownError(
                    "Facebook album publication could not be confirmed."
                ) from None

            raise
        except HTTPException:
            raise PublicationOutcomeUnknownError(
                "Facebook album publication could not be confirmed."
            ) from None

        post_id = response.get("id")

        if not isinstance(post_id, str) or not post_id.strip():
            raise PublicationOutcomeUnknownError(
                "Facebook did not return a valid post ID."
            )

        return post_id.strip()
