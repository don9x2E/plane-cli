from __future__ import annotations

import logging
import os


LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def setup_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO

    root_logger = logging.getLogger()
    if root_logger.handlers:
        root_logger.setLevel(level)
        for handler in root_logger.handlers:
            handler.setLevel(level)
        return

    logging.basicConfig(level=level, format=LOG_FORMAT)


def should_enable_debug(debug_flag: bool = False) -> bool:
    if debug_flag:
        return True
    env_value = os.getenv("PLANE_CLI_DEBUG", "").lower()
    return env_value in {"1", "true", "yes", "on"}
