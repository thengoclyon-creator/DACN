"""
scripts/setup_database.py: Tự động khởi tạo Database và nạp dữ liệu từ init_db.sql vào MySQL
"""

import sys
from pathlib import Path
import mysql.connector

# Thêm thư mục gốc vào sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

def setup_database():
    sql_file = Path(__file__).resolve().parent.parent / "init_db.sql"
    if not sql_file.exists():
        print(f"[!] Không tìm thấy file {sql_file}")
        return

    print(f"[*] Đang kết nối tới MySQL tại {DB_HOST}:{DB_PORT} (User: {DB_USER})...")
    try:
        # Bước 1: Tạo Database
        conn = mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            autocommit=True
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        cursor.close()
        conn.close()
        print(f"[+] Đã tạo / xác nhận Database: {DB_NAME}")

        # Bước 2: Kết nối trực tiếp vào Database vừa tạo và thực thi các bảng + nạp dữ liệu
        conn = mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            autocommit=True
        )
        cursor = conn.cursor()

        print(f"[*] Đang thực thi cấu trúc bảng và nạp dữ liệu từ {sql_file.name}...")
        with open(sql_file, "r", encoding="utf-8") as f:
            sql_commands = f.read()

        statements = sql_commands.split(";")
        executed = 0
        for stmt in statements:
            lines = [l for l in stmt.splitlines() if not l.strip().startswith("--")]
            clean_stmt = "\n".join(lines).strip()
            
            # Bỏ qua các lệnh CREATE DATABASE và USE vì đã kết nối trực tiếp
            if not clean_stmt or clean_stmt.upper().startswith("CREATE DATABASE") or clean_stmt.upper().startswith("USE"):
                continue

            try:
                cursor.execute(clean_stmt)
                executed += 1
            except Exception as err:
                print(f"[-] Cảnh báo trên câu lệnh: {err}")

        cursor.close()
        conn.close()
        print(f"[+] KHỞI TẠO THÀNH CÔNG! Đã thực thi {executed} câu lệnh SQL.")
        print(f"[+] Cơ sở dữ liệu '{DB_NAME}' đã sẵn sàng cùng các bảng: products, stock_history, alert_logs.")

    except Exception as e:
        print(f"[!] Lỗi kết nối hoặc khởi tạo: {e}")

if __name__ == "__main__":
    setup_database()
