"""
scripts/demo_network.py: Script demo trực quan các kỹ thuật Mạng trước Hội đồng
1. Kiểm tra kết nối HTTPS / TLS 1.3, HTTP Headers & đo độ trễ (RTT) tới Telegram Bot API
2. Giả lập rớt mạng (ConnectionError / Timeout) -> Demo thuật toán Exponential Backoff + Jitter không crash
3. Giả lập giới hạn tốc độ (HTTP 429 Too Many Requests) -> Demo đọc header Retry-After và tự gửi lại thành công
4. Demo Webhook Callback hai chiều (POST /telegram-webhook)
"""

import sys
import ssl
import socket
from pathlib import Path
from unittest.mock import MagicMock

sys.path.append(str(Path(__file__).resolve().parent.parent))

from core.telegram_client import TelegramNetworkClient
from web_app import app


def demo_1_tls_and_headers():
    print("\n" + "=" * 65)
    print("DEMO 1: BẢO MẬT KÊNH TRUYỀN HTTPS / TLS & HTTP HEADERS")
    print("=" * 65)
    host = "api.telegram.org"
    ctx = ssl.create_default_context()
    with socket.create_connection((host, 443), timeout=5) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ssock:
            print(f"[+] Đích kết nối : {host}:443")
            print(f"[+] Phiên bản TLS: {ssock.version()}")
            print(f"[+] Bộ mã hóa    : {ssock.cipher()[0]}")

    client = TelegramNetworkClient()
    print(f"[+] HTTP Headers : {client.headers}")
    ok, code, data = client._execute_request_with_backoff("getMe", {})
    if ok:
        bot_username = data.get("result", {}).get("username")
        print(f"[+] Xác thực Bot : HTTP {code} OK | @{bot_username}")


def demo_2_exponential_backoff():
    print("\n" + "=" * 65)
    print("DEMO 2: GIẢ LẬP MẤT MẠNG -> EXPONENTIAL BACKOFF + JITTER")
    print("=" * 65)
    import requests
    client = TelegramNetworkClient()
    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.json.return_value = {"ok": True, "result": {"message_id": 999}}

    # Lần 1: Lỗi kết nối | Lần 2: Timeout | Lần 3: Thành công 200 OK
    client.session.post = MagicMock(side_effect=[
        requests.exceptions.ConnectionError("Giả lập đứt mạng tạm thời"),
        requests.exceptions.Timeout("Giả lập quá thời gian chờ Timeout"),
        ok_resp,
    ])
    success, code, _ = client._execute_request_with_backoff("sendMessage", {"chat_id": "demo", "text": "test"})
    print(f"[+] Kết quả sau tự phục hồi: success={success}, HTTP={code} (Ứng dụng KHÔNG bị sập!)")


def demo_3_rate_limit_429():
    print("\n" + "=" * 65)
    print("DEMO 3: GIẢ LẬP TELEGRAM RATE LIMIT (HTTP 429) -> RETRY-AFTER")
    print("=" * 65)
    client = TelegramNetworkClient()
    rate_resp = MagicMock()
    rate_resp.status_code = 429
    rate_resp.json.return_value = {"ok": False, "parameters": {"retry_after": 2}}

    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.json.return_value = {"ok": True, "result": {"message_id": 1000}}

    client.session.post = MagicMock(side_effect=[rate_resp, ok_resp])
    success, code, _ = client._execute_request_with_backoff("sendMessage", {"chat_id": "demo", "text": "test"})
    print(f"[+] Kết quả sau khi chờ Retry-After=2s: success={success}, HTTP={code}")


def demo_4_webhook_callback():
    print("\n" + "=" * 65)
    print("DEMO 4: VÒNG PHẢN HỒI HAI CHIỀU WEBHOOK (POST /telegram-webhook)")
    print("=" * 65)
    test_client = app.test_client()
    res = test_client.post("/telegram-webhook", json={
        "callback_query": {
            "id": "demo_cb_001",
            "from": {"first_name": "Thầy Hướng Dẫn"},
            "data": "ack_1",
            "message": {"message_id": "MOCK_DEMO"}
        }
    })
    print(f"[+] Flask Webhook trả về: HTTP {res.status_code} | Body: {res.get_json()}")


if __name__ == "__main__":
    demo_1_tls_and_headers()
    demo_2_exponential_backoff()
    demo_3_rate_limit_429()
    demo_4_webhook_callback()
    print("\n[HOÀN TẤT DEMO TẤT CẢ KỸ THUẬT MẠNG]")
