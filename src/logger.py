import logging
import os
from logging.handlers import RotatingFileHandler

APP_NAME = "Lirikin"


def get_app_data_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, APP_NAME)


def get_logs_dir() -> str:
    return os.path.join(get_app_data_dir(), "logs")


def get_logger(name: str = "lirikin") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False

    try:
        log_dir = get_logs_dir()
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, "lirikin.log")
        handler = RotatingFileHandler(
            log_path,
            maxBytes=1_048_576,
            backupCount=3,
            encoding="utf-8",
        )
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    except OSError:
        logger.addHandler(logging.NullHandler())

    return logger
