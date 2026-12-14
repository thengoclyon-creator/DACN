"""
main.py: Điểm khởi chạy trung tâm của Đồ án
"Ứng dụng AI dự đoán dữ liệu và cảnh báo sớm tự động qua API"
"""

import sys
import argparse
from core.logger import logger
from core.database import db_manager
from core.pipeline import pipeline
from core.telegram_client import telegram_client

BANNER = """
========================================================================
   HỆ THỐNG DỰ ĐOÁN DỮ LIỆU & CẢNH BÁO SỚM TỰ ĐỘNG QUA API
   - Trọng tâm chuyên ngành: Giao thức Mạng, RESTful API HTTPS, Resilience
   - AI: Linear Regression & Time-Series Burn Rate (Scikit-Learn & Pandas)
   - Tự động hóa: Event-Driven Watchdog, Task Scheduler & Webhook
========================================================================
"""

def handle_test_db():
    print(BANNER)
    logger.info("Đang kiểm tra kết nối Cơ sở dữ liệu MySQL...")
    success, msg = db_manager.test_connection()
    if success:
        logger.info(f"[SUCCESS] {msg}")
    else:
        logger.warning(f"[WARNING] {msg}")
        logger.info("(*) Lưu ý: Nếu MySQL chưa bật, hệ thống sẽ tự động dùng dữ liệu dự phòng sample_data/inventory_seed.csv.")

def handle_test_telegram():
    print(BANNER)
    logger.info("Đang gửi tin nhắn thử nghiệm tới Telegram Bot API...")
    test_msg = (
        "🤖 <b>[TEST KẾT NỐI API THÀNH CÔNG]</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "Hệ thống giám sát và cảnh báo sớm AI đã kết nối thành công với Telegram của bạn!\n"
        "Giao thức: HTTPS / TLS 1.3\n"
        "Cơ chế: RESTful API với Exponential Backoff & Timeout Handling."
    )
    success, status_code, msg_id = telegram_client.send_text_message(test_msg)
    if success:
        logger.info(f"[SUCCESS] Gửi tin nhắn thành công! HTTP Status: {status_code}, Telegram Message ID: {msg_id}")
    else:
        logger.error(f"[FAILED] Không thể gửi tin nhắn. HTTP Status: {status_code}. Vui lòng kiểm tra lại TELEGRAM_BOT_TOKEN và TELEGRAM_CHAT_ID trong .env")

def handle_run_once():
    print(BANNER)
    logger.info("Đang kích hoạt quy trình AI dự đoán và cảnh báo tự động...")
    result = pipeline.run()
    print("\n--- TỔNG KẾT KẾT QUẢ PHÂN TÍCH ---")
    print(f"Tổng số mặt hàng phân tích: {result.get('total_products')}")
    print(f"Số mặt hàng chạm ngưỡng báo động: {result.get('alerts_detected')}")
    print(f"Số cảnh báo đã phát đi qua API: {result.get('alerts_sent')}")
    print("-----------------------------------")
    print("Chi tiết dự đoán từng sản phẩm:")
    for item in result.get("details", []):
        alert_str = "[CẢNH BÁO 🚨]" if item['is_alert'] else "[AN TOÀN ✅]"
        print(f" -> {alert_str} SKU: {item['sku']} ({item['product_name']}) | Tồn: {item['current_stock']} {item['unit']} | Tốc độ tiêu thụ: {item['burn_rate']}/ngày | Dự kiến hết: {item['days_remaining']} ngày")
    print("-----------------------------------\n")

def handle_watch():
    print(BANNER)
    from services.file_watcher import start_watcher_service
    start_watcher_service()

def handle_webhook():
    print(BANNER)
    from services.webhook_server import start_webhook_server
    start_webhook_server()

def handle_web():
    print(BANNER)
    from web_app import start_web_server
    start_web_server()

def main():
    parser = argparse.ArgumentParser(description="Hệ thống AI dự đoán và cảnh báo sớm qua API")
    parser.add_argument("--run-once", action="store_true", help="Chạy chu trình dự đoán và cảnh báo 1 lần")
    parser.add_argument("--web", action="store_true", help="Khởi chạy cả 2 trang Web (Client mua hàng & Server quản trị kiểm kê)")
    parser.add_argument("--watch", action="store_true", help="Chạy chế độ lắng nghe sự kiện thư mục (Watchdog)")
    parser.add_argument("--webhook", action="store_true", help="Khởi động máy chủ Webhook Flask hai chiều")
    parser.add_argument("--test-db", action="store_true", help="Kiểm tra kết nối Cơ sở dữ liệu MySQL")
    parser.add_argument("--test-telegram", action="store_true", help="Gửi tin nhắn test kết nối Telegram Bot")

    args = parser.parse_args()

    if args.web:
        handle_web()
    elif args.test_db:
        handle_test_db()
    elif args.test_telegram:
        handle_test_telegram()
    elif args.watch:
        handle_watch()
    elif args.webhook:
        handle_webhook()
    else:
        # Mặc định chạy một chu trình dự đoán
        handle_run_once()

if __name__ == "__main__":
    main()

