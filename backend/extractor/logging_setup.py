# extractor/logging_setup.py
import logging
from .config import LOG_LEVEL

def setup_logging(verbose: bool = False) -> logging.Logger:
    level = getattr(logging, LOG_LEVEL, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(levelname)s:%(name)s:%(message)s",
    )
    if verbose:
        logging.getLogger().setLevel(logging.INFO)
    return logging.getLogger("extractor")