"""
core/telegram_client.py: Phân hệ Giao thức Mạng và API (Trọng tâm chuyên ngành)
- Giao tiếp RESTful API qua HTTPS với Telegram Bot API.
- Đóng gói JSON, cấu hình HTTP Headers chuẩn, xác thực TLS/SSL.
- Kỹ thuật phục hồi lỗi mạng (Network Resilience): Exponential Backoff, Timeout, Jitter, Rate Limiting (HTTP 429).
- Hỗ trợ gửi tin nhắn cảnh báo kèm bàn phím tương tác Inline Keyboard.
"""

import time
import random
import json
import requests
from typing import Dict, Any, Optional, Tuple
from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    REQUEST_TIMEOUT_SECONDS,
    MAX_RETRY_ATTEMPTS,
    RETRY_BACKOFF_FACTOR
)
from core.logger import logger

class TelegramNetworkClient:
    """HTTP Client chuyên dụng giao tiếp Telegram RESTful API với cơ chế Network Resilience"""

    def __init__(self, bot_token: str = TELEGRAM_BOT_TOKEN, chat_id: str = TELEGRAM_CHAT_ID):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
        
        # Thiết lập HTTP Session tái sử dụng kết nối TCP (Keep-Alive)
        self.session = requests.Session()
        
        # Định nghĩa các HTTP Headers chuẩn hóa theo tiêu chuẩn RESTful API
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "InventoryAI-ResilientMonitor/1.0 (Windows NT; Python Requests)"
        }

    def _execute_request_with_backoff(self, endpoint: str, payload: Dict[str, Any]) -> Tuple[bool, int, Dict[str, Any]]:
        """
        Gửi HTTP POST Request với cơ chế Exponential Backoff & Timeout
        - Tránh sập script khi rớt mạng hoặc đứt cáp tạm thời
        - Tự động chờ khi Telegram trả về mã HTTP 429 (Too Many Requests)
        - Đo lường và log độ trễ (latency), HTTP Status Code
        """
        url = f"{self.base_url}/{endpoint}"
        attempt = 0

        while attempt < MAX_RETRY_ATTEMPTS:
            attempt += 1
            start_time = time.time()

            try:
                logger.debug(f"[HTTP POST] Gọi API tới {endpoint} (Lần thử {attempt}/{MAX_RETRY_ATTEMPTS})...")

                # Gọi API với Timeout phân tách: (Connect Timeout = 3.05s, Read Timeout = REQUEST_TIMEOUT_SECONDS)
                response = self.session.post(
                    url=url,
                    headers=self.headers,
                    data=json.dumps(payload),
                    timeout=(3.05, REQUEST_TIMEOUT_SECONDS),
                    verify=True  # Bắt buộc kiểm tra chứng chỉ số TLS/SSL
                )

                latency_ms = round((time.time() - start_time) * 1000, 2)
                status_code = response.status_code

                logger.info(f"[HTTP Response] Status: {status_code} | Độ trễ: {latency_ms}ms | Endpoint: {endpoint}")

                # 1. Trường hợp thành công (HTTP 200 OK)
                if status_code == 200:
                    data = response.json()
                    return True, status_code, data

                # 2. Trường hợp Telegram Rate Limit (HTTP 429 Too Many Requests)
                if status_code == 429:
                    res_json = response.json()
                    # Trích xuất thời gian chờ từ thông số retry_after của Telegram nếu có
                    retry_after = res_json.get("parameters", {}).get("retry_after", 3)
                    logger.warning(f"[Rate Limit 429] Telegram yêu cầu tạm dừng {retry_after}s trước khi gửi tiếp.")
                    time.sleep(retry_after)
                    continue

                # 3. Trường hợp lỗi máy chủ Telegram (HTTP 5xx Server Error)
                if 500 <= status_code < 600:
                    logger.warning(f"[Server Error {status_code}] Telegram Server gặp sự cố. Bắt đầu lùi thời gian...")
                else:
                    # Các mã lỗi phía Client (HTTP 400 Bad Request, 401 Unauthorized, 404...)
                    # Lỗi này không nên retry vì token sai hoặc cú pháp sai
                    logger.error(f"[Client Error {status_code}] Không thể hoàn thành request: {response.text}")
                    return False, status_code, response.json() if response.text else {}

            except (requests.exceptions.ConnectionError, requests.exceptions.SSLError) as net_err:
                logger.error(f"[Network Error] Mất kết nối mạng / Lỗi TLS: {net_err}")
            except requests.exceptions.Timeout as timeout_err:
                logger.error(f"[Timeout Error] Request vượt quá thời gian chờ {REQUEST_TIMEOUT_SECONDS}s: {timeout_err}")
            except requests.exceptions.RequestException as req_err:
                logger.error(f"[Request Exception] Lỗi giao thức HTTP: {req_err}")

            # Tính toán thời gian ngủ Exponential Backoff kèm độ lệch ngẫu nhiên (Jitter)
            if attempt < MAX_RETRY_ATTEMPTS:
                backoff_time = (RETRY_BACKOFF_FACTOR ** attempt) + random.uniform(0.1, 0.9)
                logger.warning(f"[Backoff Retry] Đang chờ {backoff_time:.2f}s trước khi thử lại lần {attempt + 1}...")
                time.sleep(backoff_time)

        logger.critical(f"[Network Failed] Đã thất bại toàn bộ {MAX_RETRY_ATTEMPTS} lần gửi API tới {endpoint}.")
        return False, 0, {"error": "Max retries exceeded"}

    def send_text_message(self, text: str, parse_mode: str = "HTML") -> Tuple[bool, int, Optional[str]]:
        """Gửi tin nhắn văn bản thông thường qua Telegram"""
        if not self.bot_token or self.bot_token == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
            logger.warning("[Telegram API] Bot Token chưa được cấu hình trong file .env. Bỏ qua việc gửi API thực tế.")
            return False, 0, None

        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode
        }

        success, status_code, resp_data = self._execute_request_with_backoff("sendMessage", payload)
        message_id = str(resp_data.get("result", {}).get("message_id")) if success else None
        return success, status_code, message_id

    def send_stock_alert(self, prediction_data: Dict[str, Any], webhook_url: Optional[str] = None) -> Tuple[bool, int, Optional[str]]:
        """
        Đóng gói thông báo cảnh báo sớm chuyên nghiệp kèm Inline Keyboard
        để người quản lý có thể tương tác trực tiếp trên màn hình Telegram
        """
        sku = prediction_data['sku']
        name = prediction_data['product_name']
        current_stock = prediction_data['current_stock']
        unit = prediction_data['unit']
        burn_rate = prediction_data['burn_rate']
        days_rem = prediction_data['days_remaining']
        stockout_date = prediction_data['stockout_date']
        r2 = prediction_data['r2_score']
        product_id = prediction_data['product_id']

        # Soạn nội dung cảnh báo chuyên nghiệp định dạng HTML
        message_body = (
            "🚨 <b>[HỆ THỐNG CẢNH BÁO SỚM HẾT HÀNG TỰ ĐỘNG - AI]</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 <b>Sản phẩm:</b> {name}\n"
            f"🔖 <b>Mã SKU:</b> <code>{sku}</code>\n"
            f"📊 <b>Tồn kho hiện tại:</b> <b>{current_stock}</b> {unit}\n"
            f"⚡ <b>Tốc độ tiêu thụ (Burn Rate):</b> <b>{burn_rate}</b> {unit}/ngày\n"
            "──────────────────────\n"
            f"⏳ <b>Dự báo AI cạn kiệt (Count = 0):</b> Còn <b>{days_rem} ngày</b>\n"
            f"📅 <b>Thời điểm hết hàng ước tính:</b> <i>{stockout_date}</i>\n"
            f"🎯 <b>Độ tin cậy mô hình (R²):</b> {r2:.2f} ({'Rất cao' if r2 > 0.8 else 'Trung bình'})\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚠️ <i>Khuyến nghị: Quản lý kho vui lòng lập kế hoạch nhập hàng khẩn cấp!</i>"
        )

        # Thiết lập nút tương tác Inline Keyboard (Telegram Callback Data)
        inline_keyboard = [
            [
                {
                    "text": "✅ Tiếp nhận & Xác nhận đã xem",
                    "callback_data": f"ack_{product_id}"
                },
                {
                    "text": "📦 Đã tạo phiếu nhập",
                    "callback_data": f"order_{product_id}"
                }
            ]
        ]

        payload = {
            "chat_id": self.chat_id,
            "text": message_body,
            "parse_mode": "HTML",
            "reply_markup": {
                "inline_keyboard": inline_keyboard
            }
        }

        if not self.bot_token or self.bot_token == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
            logger.warning(f"[Mock Mode] Bot Token chưa cấu hình. Cảnh báo [{sku}] được giả lập hiển thị:\n{message_body}")
            return True, 200, "MOCK_MSG_ID_12345"

        success, status_code, resp_data = self._execute_request_with_backoff("sendMessage", payload)
        message_id = str(resp_data.get("result", {}).get("message_id")) if success else None
        return success, status_code, message_id

telegram_client = TelegramNetworkClient()

