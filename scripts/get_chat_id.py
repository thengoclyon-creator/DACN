"""
scripts/get_chat_id.py: Tiện ích hỗ trợ tìm Chat ID Telegram
Hướng dẫn sử dụng:
1. Mở ứng dụng Telegram trên điện thoại/máy tính
2. Tìm bot của bạn (theo username bạn đã đặt trên @BotFather)
3. Bấm START hoặc gửi một tin nhắn bất kỳ cho bot (ví dụ: "hello")
4. Chạy script này: python scripts/get_chat_id.py
"""

import sys
import os
import requests
from pathlib import Path

# Thêm thư mục gốc vào sys.path để import config
sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import TELEGRAM_BOT_TOKEN

def fetch_chat_id():
    token = TELEGRAM_BOT_TOKEN.strip()
    if not token or token == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        print("\n[!] LỖI: Bạn chưa điền TELEGRAM_BOT_TOKEN vào file .env!")
        print("    Vui lòng mở file .env, dán mã Token từ @BotFather rồi thử lại.\n")
        return

    url = f"https://api.telegram.org/bot{token}/getUpdates"
    print(f"\n[*] Đang truy vấn Telegram API: {url}...")
    
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        
        if not data.get("ok"):
            print(f"[!] Telegram trả về lỗi: {data.get('description')}")
            return

        results = data.get("result", [])
        if not results:
            print("\n[-] Chưa tìm thấy tin nhắn nào được gửi tới Bot!")
            print("-------------------------------------------------------------------")
            print("HƯỚNG DẪN KHẮC PHỤC:")
            print("1. Mở Telegram trên điện thoại hoặc máy tính.")
            print("2. Tìm con Bot của bạn.")
            print("3. Bấm nút START hoặc nhắn cho Bot một tin nhắn bất kỳ (ví dụ: 'chao bot').")
            print("4. Chạy lại lệnh này: python scripts/get_chat_id.py")
            print("-------------------------------------------------------------------\n")
            return

        print("\n================= DANH SÁCH CHAT ID TÌM THẤY =================")
        found_ids = set()
        for item in reversed(results):
            msg = item.get("message") or item.get("channel_post") or item.get("callback_query", {}).get("message")
            if msg and "chat" in msg:
                chat = msg["chat"]
                chat_id = chat.get("id")
                chat_type = chat.get("type", "unknown")
                chat_title = chat.get("title") or f"{chat.get('first_name', '')} {chat.get('last_name', '')}".strip()
                username = chat.get("username", "không có")
                
                if chat_id not in found_ids:
                    found_ids.add(chat_id)
                    print(f"👉 CHAT ID: {chat_id}")
                    print(f"   - Tên người dùng / Group: {chat_title}")
                    print(f"   - Loại hội thoại: {chat_type}")
                    print(f"   - Username: @{username}")
                    print("--------------------------------------------------------------")

        print(f"\n=> Hãy sao chép dãy số CHAT ID ở trên và dán vào file .env:")
        print(f"   TELEGRAM_CHAT_ID={list(found_ids)[0]}\n")

    except Exception as e:
        print(f"[!] Lỗi kết nối mạng: {e}")

if __name__ == "__main__":
    fetch_chat_id()

