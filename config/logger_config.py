"""
Centralized logging configuration for the news scraping pipeline.
Logs all operations with timestamps to both console and file.
"""
import logging
import os
from datetime import datetime
from pathlib import Path


def setup_logger(name="pipeline", log_dir="logs"):
    """
    Setup logger with file and console handlers.
    
    Args:
        name: Logger name (e.g., 'pipeline', 'ani', 'pti', 'ians', 'ai_analysis')
        log_dir: Directory to store log files
    
    Returns:
        Configured logger instance
    """
    # Create logs directory if it doesn't exist
    Path(log_dir).mkdir(exist_ok=True)
    
    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    
    # Prevent duplicate handlers
    if logger.handlers:
        return logger
    
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s | %(name)s | %(levelname)s | %(filename)s:%(lineno)d | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    console_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(message)s',
        datefmt='%H:%M:%S'
    )
    
    # File handler - daily rotating log
    today = datetime.now().strftime('%Y%m%d')
    log_file = os.path.join(log_dir, f"{name}_{today}.log")
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(console_formatter)
    
    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


def log_api_error(logger, api_name, error, url=None, article_id=None, extra_context=None):
    """
    Log API-related errors with detailed context.
    
    Args:
        logger: Logger instance
        api_name: Name of the API (e.g., 'Mistral AI', 'Playwright')
        error: Exception object or error message
        url: Optional URL being processed
        article_id: Optional article ID
        extra_context: Optional dict with additional context
    """
    error_details = {
        'api': api_name,
        'error_type': type(error).__name__,
        'error_message': str(error),
        'timestamp': datetime.now().isoformat(),
    }
    
    if url:
        error_details['url'] = url
    if article_id:
        error_details['article_id'] = article_id
    if extra_context:
        error_details.update(extra_context)
    
    logger.error(
        f"API Error | {api_name} | {type(error).__name__}: {str(error)[:200]}"
    )
    logger.debug(f"Full error details: {error_details}")
    
    # Write to separate error log
    error_log_file = os.path.join("logs", f"errors_{datetime.now().strftime('%Y%m%d')}.log")
    with open(error_log_file, 'a', encoding='utf-8') as f:
        import json
        f.write(json.dumps(error_details, indent=2) + "\n" + "="*80 + "\n")


def log_api_success(logger, api_name, message, duration=None, extra_data=None):
    """
    Log successful API calls with timing information.
    
    Args:
        logger: Logger instance
        api_name: Name of the API
        message: Success message
        duration: Optional duration in seconds
        extra_data: Optional dict with additional data
    """
    log_msg = f"API Success | {api_name} | {message}"
    if duration:
        log_msg += f" | Duration: {duration:.2f}s"
    
    logger.info(log_msg)
    
    if extra_data:
        logger.debug(f"Additional data: {extra_data}")


# Create default logger instances for easy import
pipeline_logger = setup_logger("pipeline")
ani_logger = setup_logger("ani")
pti_logger = setup_logger("pti")
ians_logger = setup_logger("ians")
ai_logger = setup_logger("ai_analysis")
parser_logger = setup_logger("article_parser")
