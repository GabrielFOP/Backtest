"""Application exit codes."""

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class ExitCodes:
    """Exit codes used by the application entry point."""

    SUCCESS: int = 0
    ERROR: int = 1
    INTERRUPTED: int = 130


EXIT_CODES: Final[ExitCodes] = ExitCodes()
