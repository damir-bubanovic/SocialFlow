"""Format exception diagnostics without exposing sensitive data."""

from pathlib import Path

from socialflow.core.graph_api_error import GraphApiError


class DiagnosticFormatter:
    """Produce safe diagnostic information for application logs."""

    @staticmethod
    def format(error: Exception) -> str:
        """Return structured diagnostics without raw exception messages."""
        parts = [
            f"exception={type(error).__name__}",
        ]

        if isinstance(error, GraphApiError):
            if error.status_code is not None:
                parts.append(f"http_status={error.status_code}")

            if error.code is not None:
                parts.append(f"api_code={error.code}")

            if error.subcode is not None:
                parts.append(f"api_subcode={error.subcode}")

            parts.append(
                f"transient={str(error.is_transient).lower()}"
            )

        traceback = error.__traceback__

        if traceback is not None:
            while traceback.tb_next is not None:
                traceback = traceback.tb_next

            filename = Path(
                traceback.tb_frame.f_code.co_filename
            ).name

            parts.append(
                f"source={filename}:{traceback.tb_lineno}"
            )

        return " | ".join(parts)