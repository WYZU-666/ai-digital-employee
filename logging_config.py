"""
日志配置模块
- 按日期分文件存储（logs/YYYY-MM-DD.log）
- 分级别输出（INFO/WARNING/ERROR）
- 自动清理30天前的旧日志
- 控制台同步输出（方便开发调试）
"""

import os
import logging
from logging.handlers import TimedRotatingFileHandler
from datetime import datetime
import glob

# 日志目录（基于项目目录）
_PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(_PROJECT_DIR, "logs")

# 日志级别（从 .env 读取，默认 INFO）
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()


def cleanup_old_logs(max_days: int = 30):
    """清理超过 max_days 天的旧日志文件"""
    try:
        import time
        now = time.time()
        cutoff = now - max_days * 86400
        for log_file in glob.glob(os.path.join(LOG_DIR, "*.log")):
            if os.path.isfile(log_file) and os.path.getmtime(log_file) < cutoff:
                os.remove(log_file)
    except Exception:
        pass


def setup_logger(name: str = "ai_employee") -> logging.Logger:
    """
    获取配置好的 logger 实例。
    
    用法：
        from logging_config import setup_logger
        logger = setup_logger()
        logger.info("服务启动")
        logger.error("出错了", exc_info=True)
    """
    # 确保日志目录存在
    os.makedirs(LOG_DIR, exist_ok=True)

    # 清理旧日志
    cleanup_old_logs()

    logger = logging.getLogger(name)
    
    # 防止重复添加 handler
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))

    # 日志格式
    fmt = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. 文件 handler：按天轮转，保留30天
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = os.path.join(LOG_DIR, f"{today}.log")
    file_handler = TimedRotatingFileHandler(
        filename=log_file,
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8"
    )
    file_handler.suffix = "%Y-%m-%d"
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    # 2. 控制台 handler（开发调试用）
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    return logger


# 全局 logger 实例，直接 import 即可使用
logger = setup_logger()
