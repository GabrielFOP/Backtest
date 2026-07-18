"""Application settings loaded from the ``.env`` file.

Deliberately simple: ``python-dotenv`` fills ``os.environ`` and plain
module-level constants read from it (see ``example.env`` for the keys).
"""

import os
from pathlib import Path
from typing import Final

from dotenv import load_dotenv

load_dotenv()

LOGS_DIR: Final[Path] = Path(os.getenv("LOGS_DIR", "logs"))
DATABASE_DIR: Final[Path] = Path(os.getenv("DATABASE_DIR", "database"))
DATABASE_URI: Final[str] = str(DATABASE_DIR / "database.duckdb")
