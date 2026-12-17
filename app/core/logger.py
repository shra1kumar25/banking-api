
import logging
import os
from logging.handlers import RotatingFileHandler

LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FORMAT = (
    "%(asctime)s | %(levelname)s | "
    "%(name)s | %(message)s"
)

formatter = logging.Formatter(LOG_FORMAT)

# Application log
app_handler = RotatingFileHandler(
    "logs/application.log",
    maxBytes=5 * 1024 * 1024,
    backupCount=5
)
app_handler.setFormatter(formatter)

# Transaction log
transaction_handler = RotatingFileHandler(
    "logs/transactions.log",
    maxBytes=5 * 1024 * 1024,
    backupCount=5
)
transaction_handler.setFormatter(formatter)

logger = logging.getLogger("banking")
logger.setLevel(logging.INFO)
logger.addHandler(app_handler)
logger.addHandler(logging.StreamHandler())
logger.propagate = False

transaction_logger = logging.getLogger("banking.transactions")
transaction_logger.setLevel(logging.INFO)
transaction_logger.addHandler(transaction_handler)
transaction_logger.addHandler(logging.StreamHandler())
transaction_logger.propagate = False
