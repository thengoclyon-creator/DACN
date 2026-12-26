"""
config.py: Quản lý cấu hình tập trung cho toàn bộ hệ thống
Đọc các tham số bảo mật và vận hành từ file .env
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Xác định thư mục gốc của dự án
BASE_DIR = Path(__file__).resolve().parent

# Nạp các biến môi trường từ .env
load_dotenv(BASE_DIR / ".env")

# 1. Cấu hình Telegram Bot API
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

# 2. Cấu hình Cơ sở dữ liệu MySQL
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "inventory_ai_db")

# 3. Cấu hình AI & Ngưỡng cảnh báo
# Nếu số ngày dự đoán còn lại <= ALERT_THRESHOLD_DAYS -> Bắn cảnh báo
ALERT_THRESHOLD_DAYS = float(os.getenv("ALERT_THRESHOLD_DAYS", "3.0"))

# 4. Cấu hình Network Resilience (Độ tin cậy giao thức mạng)
REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "10.0"))
MAX_RETRY_ATTEMPTS = int(os.getenv("MAX_RETRY_ATTEMPTS", "4"))
RETRY_BACKOFF_FACTOR = float(os.getenv("RETRY_BACKOFF_FACTOR", "2.0"))

# 5. Đường dẫn thư mục và file
INCOMING_DATA_DIR = BASE_DIR / os.getenv("INCOMING_DATA_DIR", "data/incoming")
LOG_FILE_PATH = BASE_DIR / os.getenv("LOG_FILE_PATH", "logs/system.log")
SAMPLE_CSV_PATH = BASE_DIR / "sample_data" / "inventory_seed.csv"

# 6. Cấu hình Webhook Server (Flask)
WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "0.0.0.0")
WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "5000"))

# 7. Cấu hình Gmail SMTP gửi OTP
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").replace(" ", "").strip()
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "SmartStore").strip()
SMTP_TIMEOUT_SECONDS = float(os.getenv("SMTP_TIMEOUT_SECONDS", "15.0"))

# 8. Cấu hình Webhook tự động xác nhận chuyển khoản MB Bank (SePay / Casso)
BANK_WEBHOOK_SECRET = os.getenv("BANK_WEBHOOK_SECRET", "").strip()

# Tạo sẵn thư mục logs và data nếu chưa có
LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
INCOMING_DATA_DIR.mkdir(parents=True, exist_ok=True)

