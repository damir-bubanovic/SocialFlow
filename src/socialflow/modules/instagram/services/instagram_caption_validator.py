MAX_INSTAGRAM_CAPTION_LENGTH = 2200


def validate_instagram_caption(caption: object) -> None:
    """Validate a caption before Instagram publication."""
    if not isinstance(caption, str):
        raise ValueError(
            "Instagram caption must be a string."
        )

    if len(caption) > MAX_INSTAGRAM_CAPTION_LENGTH:
        raise ValueError(
            "Instagram caption exceeds the maximum "
            f"of {MAX_INSTAGRAM_CAPTION_LENGTH} characters "
            f"({len(caption)} characters)."
        )