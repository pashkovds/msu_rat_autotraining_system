
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

def setup_logger(name: str, log_file: str = "environment_server.log") -> logging.Logger:
    """Nastroyka loggera s vyvodom v console i file"""
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    
    # Formatter
    formatter = logging.Formatter(
        ' %(name)s - %(levelname)s - %(funcName)s - %(lineno)d -  %(message)s'
    )
    
    # Handler for konsoli (docker logs)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger

main_logger = setup_logger("environment_server")