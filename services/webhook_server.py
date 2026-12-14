"""
services/webhook_server.py: Phân hệ Webhook hai chiều (Bidirectional Webhook)
Mở Web Server Flask cục bộ để nhận phản hồi tương tác từ người quản trị qua Telegram:
- Nhận Callback Query khi bấm nút "Xác nhận đã xem cảnh báo"
- Cập nhật cơ sở dữ liệu MySQL trạng thái ACKNOWLEDGED
- Gửi HTTP response trả về xác nhận cho Telegram
"""

from flask import Flask, request, jsonify
import requests
from datetime import datetime
from config import WEBHOOK_HOST, WEBHOOK_PORT, TELEGRAM_BOT_TOKEN
from core.logger import logger
from core.database import db_manager

app = Flask(__name__)

@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "system": "Inventory AI Early Warning System",
        "service": "Telegram Webhook Listener",
        "status": "RUNNING",
        "timestamp": datetime.now().isoformat()
    }), 200

@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "healthy"}), 200

@app.route("/telegram-webhook", methods=["POST"])
def telegram_webhook():
    """
    Endpoint tiếp nhận các sự kiện Webhook từ Telegram
    Đặc biệt xử lý callback_query khi quản lý bấm nút trên tin nhắn cảnh báo
    """
    update = request.get_json(force=True, silent=True)
    if not update:
        logger.warning("[Webhook] Nhận request không chứa dữ liệu JSON hợp lệ.")
        return jsonify({"status": "bad request"}), 400

    logger.info(f"[Webhook Received] Nhận gói tin từ Telegram: {update}")

    # Xử lý sự kiện Callback Query từ Inline Keyboard
    if "callback_query" in update:
        cb = update["callback_query"]
        cb_id = cb.get("id")
        user = cb.get("from", {})
        user_name = user.get("first_name", "Quản trị viên")
        cb_data = cb.get("data", "")
        message = cb.get("message", {})
        msg_id = str(message.get("message_id", ""))

        logger.info(f"[Callback Click] Người dùng '{user_name}' đã bấm nút: {cb_data} trên tin nhắn #{msg_id}")

        # Phân tích cú pháp dữ liệu callback: ví dụ 'ack_1' hoặc 'order_1'
        if cb_data.startswith("ack_"):
            product_id = cb_data.split("_")[1]
            # Cập nhật cơ sở dữ liệu
            db_manager.acknowledge_alert(message_id=msg_id, acknowledged_by=user_name)
            resp_text = f"✅ Đã tiếp nhận cảnh báo cho sản phẩm #{product_id}!"
        elif cb_data.startswith("order_"):
            product_id = cb_data.split("_")[1]
            resp_text = f"📦 Đã ghi nhận phiếu đặt hàng khẩn cấp cho sản phẩm #{product_id}!"
        else:
            resp_text = "Đã ghi nhận thao tác của bạn."

        # Phản hồi lại cho ứng dụng Telegram để tắt icon loading trên nút bấm (answerCallbackQuery)
        if TELEGRAM_BOT_TOKEN and TELEGRAM_BOT_TOKEN != "YOUR_TELEGRAM_BOT_TOKEN_HERE":
            answer_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/answerCallbackQuery"
            try:
                requests.post(answer_url, json={
                    "callback_query_id": cb_id,
                    "text": resp_text,
                    "show_alert": True  # Hiển thị popup thông báo trực tiếp trên điện thoại
                }, timeout=5)
            except Exception as e:
                logger.error(f"[Webhook Error] Không thể gửi answerCallbackQuery: {e}")

        return jsonify({"status": "ok", "action": cb_data, "user": user_name}), 200

    return jsonify({"status": "ignored"}), 200

@app.route("/simulate-callback", methods=["POST"])
def simulate_callback():
    """
    Endpoint giả lập để giáo viên hoặc sinh viên test tính năng tương tác hai chiều
    ngay trên localhost mà không cần mở Port ra ngoài Internet (ngrok)
    """
    data = request.get_json(force=True, silent=True) or {}
    product_id = data.get("product_id", 1)
    user_name = data.get("user", "Admin Giả Lập")
    fake_msg_id = data.get("message_id", "MOCK_MSG_ID_12345")

    logger.info(f"[Giả lập Callback] Tiếp nhận xác nhận cảnh báo cho Product #{product_id} từ {user_name}")
    db_manager.acknowledge_alert(message_id=fake_msg_id, acknowledged_by=user_name)
    
    return jsonify({
        "status": "success",
        "message": f"Cảnh báo sản phẩm #{product_id} đã được xác nhận bởi {user_name}.",
        "updated_at": datetime.now().isoformat()
    }), 200

def start_webhook_server():
    """Khởi chạy máy chủ Webhook Flask"""
    logger.info(f"[*] Khởi động máy chủ Webhook tại http://{WEBHOOK_HOST}:{WEBHOOK_PORT}")
    logger.info(f"(*) Đường dẫn nhận Webhook Telegram: http://{WEBHOOK_HOST}:{WEBHOOK_PORT}/telegram-webhook")
    logger.info(f"(*) Đường dẫn test giả lập: http://{WEBHOOK_HOST}:{WEBHOOK_PORT}/simulate-callback")
    app.run(host=WEBHOOK_HOST, port=WEBHOOK_PORT, debug=False)

if __name__ == "__main__":
    start_webhook_server()

