import re


def validate_graph_api_request(
    path: str,
    access_token: str,
    params: dict[str, str] | None,
    *,
    missing_token_message: str,
) -> None:
    """Validate Graph API paths, tokens, and parameters."""

    if (
        not isinstance(path, str)
        or not path
        or path.startswith("/")
        or "?" in path
        or "#" in path
        or "\\" in path
    ):
        raise ValueError("Invalid Graph API resource path.")

    segments = path.split("/")

    if any(
        not segment
        or segment in (".", "..")
        or not re.fullmatch(r"[A-Za-z0-9_.-]+", segment)
        for segment in segments
    ):
        raise ValueError("Invalid Graph API resource path.")

    if not isinstance(access_token, str) or not access_token.strip():
        raise ValueError(missing_token_message)

    if params is not None:
        if not isinstance(params, dict):
            raise ValueError(
                "Graph API parameters must be a dictionary."
            )

        if any(
            not isinstance(key, str)
            or not key
            or not isinstance(value, str)
            for key, value in params.items()
        ):
            raise ValueError(
                "Graph API parameters must contain "
                "non-empty string keys and string values."
            )

        if any(
            key.lower() == "access_token"
            for key in params
        ):
            raise ValueError(
                "Access tokens must be sent in the "
                "Authorization header."
            )
