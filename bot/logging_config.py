import logging
import os
import re

# Resolve base directory of the project
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_FILE_PATH = os.path.join(BASE_DIR, "bot.log")

def sanitize_message(message: str, api_key: str = None, secret_key: str = None) -> str:
    """
    Masks sensitive data such as API keys, secrets, and cryptographic signatures in a log message.
    """
    if not isinstance(message, str):
        message = str(message)
    
    # Mask explicit API Key and Secret values
    if api_key and len(api_key) > 4:
        message = message.replace(api_key, "********")
    if secret_key and len(secret_key) > 4:
        message = message.replace(secret_key, "********")
        
    # Mask signatures in query strings (e.g., signature=abcdef123...)
    message = re.sub(r'signature=[a-fA-F0-9]{64}', 'signature=********', message)
    # Mask standard headers containing API key
    message = re.sub(r"'X-MBX-APIKEY':\s*'[^']+'", "'X-MBX-APIKEY': '********'", message)
    message = re.sub(r'"X-MBX-APIKEY":\s*"[^"]+"', '"X-MBX-APIKEY": "********"', message)
    
    return message

class SanitizingFormatter(logging.Formatter):
    """
    Custom Formatter that intercepts and masks API keys, secrets, and signatures in log messages.
    """
    def __init__(self, fmt=None, datefmt=None, api_key=None, secret_key=None):
        super().__init__(fmt, datefmt)
        self.api_key = api_key
        self.secret_key = secret_key

    def format(self, record):
        # Prevent mutating standard library records directly by working on message copies
        original_msg = record.msg
        if isinstance(record.msg, str):
            record.msg = sanitize_message(record.msg, self.api_key, self.secret_key)
        
        result = super().format(record)
        
        # Restore original message to avoid side effects on other loggers
        record.msg = original_msg
        return result

def setup_logging(api_key: str = None, secret_key: str = None):
    """
    Configures and initializes logging handlers for the trading bot.
    """
    logger = logging.getLogger("trading_bot")
    logger.setLevel(logging.DEBUG)
    
    # Avoid attaching duplicate handlers if loggers are reinitialized
    if logger.handlers:
        # Dynamically update existing formatters with credentials to mask
        for handler in logger.handlers:
            if isinstance(handler.formatter, SanitizingFormatter):
                handler.formatter.api_key = api_key
                handler.formatter.secret_key = secret_key
        return logger

    # Formatting syntax
    file_format = "%(asctime)s | %(levelname)-8s | %(filename)s:%(lineno)d | %(message)s"
    console_format = "%(asctime)s | %(levelname)-8s | %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    # Instantiate formatters
    file_formatter = SanitizingFormatter(file_format, date_format, api_key, secret_key)
    console_formatter = SanitizingFormatter(console_format, date_format, api_key, secret_key)

    # 1. File Handler (Captures everything down to DEBUG)
    file_handler = logging.FileHandler(LOG_FILE_PATH, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_formatter)

    # 2. Console Handler (Keeps CLI output clean with INFO and above)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(console_formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger

# Access instance throughout packages
logger = logging.getLogger("trading_bot")
