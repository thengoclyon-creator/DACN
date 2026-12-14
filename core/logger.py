"""
core/logger.py: Cấu hình hệ thống ghi log chuyên nghiệp (System Logging)
Ghi log đồng thời ra màn hình điều khiển (Console) và file logs/system.log
Lưu vết: HTTP status code, thời gian phản hồi, retry attempts, AI predictions
"""

import sys
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from config import LOG_FILE_PATH

def setup_logger(name: str = "InventoryAI") -> logging.Logger:
    """
    Khởi tạo và cấu hình Logger chuẩn hóa
    """
    logger = logging.getLogger(name)
    
    # Tránh gắn duplicate handler nếu hàm được gọi nhiều lần
    if logger.hasHandlers():
        return logger
        
    logger.setLevel(logging.DEBUG)

    # Định dạng chuẩn kỹ thuật cho hệ thống giám sát mạng & AI
    log_format = logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)-7s] [%(name)s:%(funcName)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. Console Handler (Xuất ra màn hình terminal)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(log_format)
    logger.addHandler(console_handler)

    # 2. Rotating File Handler (Lưu vào file system.log, tự động xoay vòng khi đạt 5MB, giữ 5 bản backup)
    LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        filename=LOG_FILE_PATH,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=5,
        encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(log_format)
    logger.addHandler(file_handler)

    return logger

# Tạo sẵn instance mặc định để tái sử dụng
logger = setup_logger("InventoryAI")

