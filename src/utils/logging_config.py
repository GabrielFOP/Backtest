"""Centralised logging configuration."""

import logging
from logging.handlers import TimedRotatingFileHandler

from configs.configs import LOGS_DIR


def _setup_logging() -> None:
    """Debug-only logging, one file per day rotated at midnight."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    handler = TimedRotatingFileHandler(
        LOGS_DIR / "backtest.log",
        when="midnight",
        encoding="utf-8",
        utc=True,
    )
    logging.basicConfig(
        level=logging.DEBUG,
        handlers=[handler],
        format=(
            "%(asctime)s.%(msecs)03d "
            "%(levelname)-8s "
            "pid=%(process)06d "
            "tid=%(thread)06d "
            "%(pathname)s:%(lineno)d "
            "%(funcName)s "
            "%(name)s "
            "%(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logging.getLogger("urllib3").setLevel(logging.INFO)
