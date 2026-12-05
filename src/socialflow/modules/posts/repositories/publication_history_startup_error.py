class PublicationHistoryStartupError(RuntimeError):
    """Publication history could not be initialized safely."""

    MESSAGE = (
        "Could not load publication history. "
        "Check the publication history file before "
        "restarting SocialFlow."
    )

    def __init__(self) -> None:
        super().__init__(self.MESSAGE)