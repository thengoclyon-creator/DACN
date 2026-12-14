"""
scripts/migrate_web_tables.py: Bổ sung bảng orders và cột giá bán cho web client/server
"""

import sys
from pathlib import Path
import mysql.connector

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

def run_migration():
    print(f"[*] Đang kết nối tới MySQL {DB_HOST}:{DB_PORT}...")
    try:
        conn = mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            autocommit=True
        )
        cursor = conn.cursor()

        # 1. Thêm cột price và image_url vào bảng products nếu chưa có
        try:
            cursor.execute("ALTER TABLE products ADD COLUMN price DECIMAL(12, 2) DEFAULT 50000 AFTER unit;")
            print("[+] Đã thêm cột price vào bảng products.")
        except mysql.connector.Error as e:
            if "Duplicate column name" in str(e):
                print("[-] Cột price đã tồn tại.")
            else:
                print(f"[-] Lỗi thêm cột price: {e}")

        try:
            cursor.execute("ALTER TABLE products ADD COLUMN image_icon VARCHAR(50) DEFAULT 'fa-box' AFTER price;")
            print("[+] Đã thêm cột image_icon vào bảng products.")
        except mysql.connector.Error as e:
            if "Duplicate column name" in str(e):
                print("[-] Cột image_icon đã tồn tại.")
            else:
                print(f"[-] Lỗi thêm cột image_icon: {e}")

        # 2. Tạo bảng orders để lưu vết đơn mua hàng từ web client
        create_orders_sql = """
        CREATE TABLE IF NOT EXISTS orders (
            id INT AUTO_INCREMENT PRIMARY KEY,
            order_code VARCHAR(50) NOT NULL UNIQUE,
            customer_name VARCHAR(100) NOT NULL,
            customer_phone VARCHAR(20),
            product_id INT NOT NULL,
            quantity INT NOT NULL,
            total_price DECIMAL(12, 2) DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """
        cursor.execute(create_orders_sql)
        print("[+] Đã tạo / kiểm tra bảng orders thành công.")

        # 3. Cập nhật giá bán và icon đẹp cho các sản phẩm mẫu
        cursor.execute("UPDATE products SET price = 195000, image_icon = 'fa-wheat-awn' WHERE sku = 'GAO-ST25';")
        cursor.execute("UPDATE products SET price = 75000, image_icon = 'fa-mask-face' WHERE sku = 'KHAU-TRANG-N95';")
        cursor.execute("UPDATE products SET price = 38000, image_icon = 'fa-bottle-water' WHERE sku = 'SUA-TUOI-1L';")
        cursor.execute("UPDATE products SET price = 120000, image_icon = 'fa-mug-hot' WHERE sku = 'CA-PHE-ROBUSTA';")
        print("[+] Đã cập nhật giá bán niêm yết cho các sản phẩm.")

        cursor.close()
        conn.close()
        print("[+] HOÀN TẤT MIGRATION DỮ LIỆU CHO HỆ THỐNG WEB!")

    except Exception as e:
        print(f"[!] Lỗi migration: {e}")

if __name__ == "__main__":
    run_migration()

