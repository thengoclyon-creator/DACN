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

        try:
            cursor.execute("ALTER TABLE products ADD COLUMN image_url VARCHAR(500) DEFAULT NULL AFTER image_icon;")
            print("[+] Đã thêm cột image_url vào bảng products.")
        except mysql.connector.Error as e:
            if "Duplicate column name" in str(e):
                print("[-] Cột image_url đã tồn tại.")
            else:
                print(f"[-] Lỗi thêm cột image_url: {e}")

        # 2. Tạo bảng orders để lưu vết đơn mua hàng từ web client
        create_orders_sql = """
        CREATE TABLE IF NOT EXISTS orders (
            id INT AUTO_INCREMENT PRIMARY KEY,
            order_code VARCHAR(50) NOT NULL UNIQUE,
            account_id INT NULL,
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

        try:
            cursor.execute("ALTER TABLE orders ADD COLUMN account_id INT NULL AFTER order_code;")
            print("[+] Đã thêm cột account_id vào bảng orders.")
        except mysql.connector.Error as e:
            if "Duplicate column name" not in str(e):
                print(f"[-] Lưu ý cột account_id: {e}")

        # 2.5 Tạo bảng accounts (tài khoản) phục vụ đăng ký, đăng nhập, phân quyền, quên mật khẩu
        create_accounts_sql = """
        CREATE TABLE IF NOT EXISTS accounts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) NOT NULL UNIQUE,
            full_name VARCHAR(100) NOT NULL,
            email VARCHAR(120) UNIQUE,
            phone VARCHAR(20) DEFAULT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role VARCHAR(20) NOT NULL DEFAULT 'customer',
            reset_code VARCHAR(20) DEFAULT NULL,
            reset_expires_at DATETIME DEFAULT NULL,
            is_active TINYINT(1) DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """
        cursor.execute(create_accounts_sql)
        print("[+] Đã tạo / kiểm tra bảng accounts thành công.")

        # Tạo tài khoản mẫu (admin & customer) nếu chưa tồn tại
        from werkzeug.security import generate_password_hash
        default_accounts = [
            ("admin", "Quản Trị Viên Kho", "admin@smartstore.vn", "0900000001", generate_password_hash("admin123"), "admin"),
            ("khachhang", "Nguyễn Văn A", "khachhang@smartstore.vn", "0988776655", generate_password_hash("123456"), "customer"),
        ]
        for uname, fname, email, phone, phash, role in default_accounts:
            cursor.execute("SELECT id FROM accounts WHERE username = %s;", (uname,))
            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO accounts (username, full_name, email, phone, password_hash, role)
                    VALUES (%s, %s, %s, %s, %s, %s);
                """, (uname, fname, email, phone, phash, role))
                print(f"[+] Đã tạo tài khoản mẫu: {uname} (role={role})")

        # 3. Cập nhật giá bán, icon và hình ảnh đẹp cho các sản phẩm mẫu
        cursor.execute("UPDATE products SET price = 195000, image_icon = 'fa-wheat-awn', image_url = '/static/images/products/gao-st25.svg' WHERE sku = 'GAO-ST25';")
        cursor.execute("UPDATE products SET price = 75000, image_icon = 'fa-mask-face', image_url = '/static/images/products/khau-trang-n95.svg' WHERE sku = 'KHAU-TRANG-N95';")
        cursor.execute("UPDATE products SET price = 38000, image_icon = 'fa-bottle-water', image_url = '/static/images/products/sua-tuoi.svg' WHERE sku = 'SUA-TUOI-1L';")
        cursor.execute("UPDATE products SET price = 120000, image_icon = 'fa-mug-hot', image_url = '/static/images/products/ca-phe.svg' WHERE sku = 'CA-PHE-ROBUSTA';")
        cursor.execute("UPDATE products SET image_url = '/static/images/products/coca.svg' WHERE sku = 'COCA-350ML' AND (image_url IS NULL OR image_url = '');")
        cursor.execute("UPDATE products SET image_url = '/static/images/products/pepsi.svg' WHERE sku = 'PEPSI_500ML' AND (image_url IS NULL OR image_url = '');")
        cursor.execute("UPDATE products SET image_url = '/static/images/products/redbull.svg' WHERE sku = 'REDBULL-TEST' AND (image_url IS NULL OR image_url = '');")
        cursor.execute("UPDATE products SET image_url = '/static/images/products/sprite.svg' WHERE sku = 'SPRITE-500' AND (image_url IS NULL OR image_url = '');")
        print("[+] Đã cập nhật giá bán và hình ảnh sản phẩm trong MySQL.")

        cursor.close()
        conn.close()
        print("[+] HOÀN TẤT MIGRATION DỮ LIỆU CHO HỆ THỐNG WEB!")

    except Exception as e:
        print(f"[!] Lỗi migration: {e}")

if __name__ == "__main__":
    run_migration()

