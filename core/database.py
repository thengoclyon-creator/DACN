"""
core/database.py: Module quản lý kết nối và truy vấn Cơ sở dữ liệu MySQL chính (Primary)
Hỗ trợ Laragon / XAMPP (Port 3307 / 3306)
Đồng thời có cơ chế tự động Fallback sang SQLite nếu dịch vụ MySQL chưa bật.
"""

import os
import uuid
import random
import sqlite3
import socket
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Dict, Any
import pandas as pd
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
from core.logger import logger

SQLITE_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "inventory_store.db"

class DatabaseManager:
    """Quản lý kết nối MySQL trực tiếp cho toàn bộ hệ thống"""

    def __init__(self):
        self.mysql_config = {
            "host": DB_HOST,
            "port": DB_PORT,
            "user": DB_USER,
            "password": DB_PASSWORD,
            "database": DB_NAME,
            "connect_timeout": 2
        }
        self.use_mysql = False
        self._sqlite_initialized = False
        self._mysql_accounts_initialized = False
        self._detect_and_connect_mysql()

    def _is_port_open(self, host: str, port: int) -> bool:
        """Kiểm tra nhanh cổng mạng trong 0.1s bằng socket"""
        try:
            with socket.create_connection((host, port), timeout=0.15):
                return True
        except OSError:
            return False

    def _detect_and_connect_mysql(self) -> bool:
        """Tự động phát hiện và kết nối cổng MySQL (3307 XAMPP hoặc 3306)"""
        candidate_ports = [self.mysql_config.get("port", 3307)]
        if 3307 not in candidate_ports: candidate_ports.append(3307)
        if 3306 not in candidate_ports: candidate_ports.append(3306)

        for port in candidate_ports:
            if self._is_port_open(self.mysql_config["host"], port):
                try:
                    cfg = dict(self.mysql_config)
                    cfg["port"] = port
                    conn = mysql.connector.connect(**cfg)
                    if conn.is_connected():
                        self.mysql_config["port"] = port
                        self.use_mysql = True
                        if not self._mysql_accounts_initialized:
                            self._ensure_mysql_accounts_schema(conn)
                            self._mysql_accounts_initialized = True
                        conn.close()
                        logger.info(f"[MySQL Primary] Đã kết nối thành công tới MySQL '{DB_NAME}' tại cổng {port}!")
                        return True
                except Exception as e:
                    logger.warning(f"Cổng {port} mở nhưng chưa xác thực được MySQL: {e}")

        self.use_mysql = False
        logger.warning("[Database] Không thể kết nối MySQL (cổng 3307/3306). Hệ thống sẽ chuyển sang chế độ SQLite dự phòng.")
        return False

    def get_connection(self):
        """Khởi tạo kết nối trực tiếp tới MySQL"""
        self._detect_and_connect_mysql()
        if self.use_mysql:
            return mysql.connector.connect(**self.mysql_config)
        raise ConnectionError("MySQL không khả dụng")

    def _get_sqlite_conn(self):
        """Khởi tạo kết nối SQLite dự phòng"""
        SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(SQLITE_DB_PATH), timeout=15.0)
        conn.row_factory = sqlite3.Row
        if not self._sqlite_initialized:
            self._ensure_sqlite_schema(conn)
            self._sqlite_initialized = True
        return conn

    def _ensure_sqlite_schema(self, conn: sqlite3.Connection):
        """Đảm bảo các bảng tối thiểu tồn tại trên SQLite dự phòng"""
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
        except sqlite3.OperationalError:
            pass
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                product_name TEXT NOT NULL,
                category TEXT DEFAULT 'Khác',
                unit TEXT DEFAULT 'Cái',
                price REAL DEFAULT 50000,
                image_icon TEXT DEFAULT 'fa-box',
                image_url TEXT DEFAULT NULL,
                min_threshold INTEGER DEFAULT 10,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS stock_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                record_timestamp DATETIME NOT NULL,
                stock_count INTEGER NOT NULL,
                notes TEXT
            );
            CREATE TABLE IF NOT EXISTS alert_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                predicted_burn_rate REAL,
                days_remaining REAL,
                http_status_code INTEGER,
                telegram_message_id TEXT,
                status TEXT DEFAULT 'SENT',
                acknowledged_by TEXT,
                acknowledged_at DATETIME,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_code TEXT NOT NULL UNIQUE,
                account_id INTEGER NULL,
                customer_name TEXT NOT NULL,
                customer_phone TEXT,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                total_price REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE,
                phone TEXT,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'customer',
                reset_code TEXT,
                reset_expires_at DATETIME,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS restock_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_code TEXT NOT NULL UNIQUE,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                notes TEXT,
                requested_by TEXT NOT NULL,
                telegram_chat_id TEXT,
                telegram_message_id TEXT,
                status TEXT NOT NULL DEFAULT 'PENDING',
                approved_by TEXT,
                approved_at DATETIME,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # Đảm bảo cột account_id và image_url tồn tại nếu bảng đã tạo trước đó
        try:
            conn.execute("ALTER TABLE orders ADD COLUMN account_id INTEGER NULL;")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE products ADD COLUMN image_url TEXT DEFAULT NULL;")
        except sqlite3.OperationalError:
            pass
        self._seed_default_images_sqlite(conn)
        self._seed_default_accounts_sqlite(conn)
        conn.commit()

    def _seed_default_images_sqlite(self, conn: sqlite3.Connection):
        """Gán ảnh mặc định cho các sản phẩm sẵn có nếu chưa có image_url"""
        sku_map = {
            "GAO-ST25": "/static/images/products/gao-st25.svg",
            "KHAU-TRANG-N95": "/static/images/products/khau-trang-n95.svg",
            "SUA-TUOI-1L": "/static/images/products/sua-tuoi.svg",
            "CA-PHE-ROBUSTA": "/static/images/products/ca-phe.svg",
            "COCA-350ML": "/static/images/products/coca.svg",
            "PEPSI_500ML": "/static/images/products/pepsi.svg",
            "REDBULL-TEST": "/static/images/products/redbull.svg",
            "SPRITE-500": "/static/images/products/sprite.svg",
        }
        for sku_code, img_path in sku_map.items():
            conn.execute(
                "UPDATE products SET image_url = ? WHERE sku = ? AND (image_url IS NULL OR image_url = '');",
                (img_path, sku_code),
            )

    def _seed_default_accounts_sqlite(self, conn: sqlite3.Connection):
        """Khởi tạo 2 tài khoản mặc định trên SQLite nếu chưa có"""
        defaults = [
            ("admin", "Quản Trị Viên Kho", "admin@smartstore.vn", "0900000001", "admin123", "admin"),
            ("khachhang", "Nguyễn Văn A", "khachhang@smartstore.vn", "0988776655", "123456", "customer"),
        ]
        for uname, fname, email, phone, raw_pw, role in defaults:
            row = conn.execute("SELECT id FROM accounts WHERE username = ?;", (uname,)).fetchone()
            if not row:
                conn.execute("""
                    INSERT INTO accounts (username, full_name, email, phone, password_hash, role)
                    VALUES (?, ?, ?, ?, ?, ?);
                """, (uname, fname, email, phone, generate_password_hash(raw_pw), role))

    def _ensure_mysql_accounts_schema(self, conn):
        """Tự động tạo bảng accounts và cột account_id trên MySQL nếu chưa có"""
        try:
            cur = conn.cursor()
            cur.execute("""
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
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS restock_requests (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    request_code VARCHAR(50) NOT NULL UNIQUE,
                    product_id INT NOT NULL,
                    quantity INT NOT NULL,
                    notes VARCHAR(255) DEFAULT NULL,
                    requested_by VARCHAR(100) NOT NULL,
                    telegram_chat_id VARCHAR(60) DEFAULT NULL,
                    telegram_message_id VARCHAR(60) DEFAULT NULL,
                    status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
                    approved_by VARCHAR(100) DEFAULT NULL,
                    approved_at DATETIME DEFAULT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            try:
                cur.execute("ALTER TABLE orders ADD COLUMN account_id INT NULL AFTER order_code;")
            except mysql.connector.Error:
                pass
            try:
                cur.execute("ALTER TABLE products ADD COLUMN image_url VARCHAR(500) DEFAULT NULL AFTER image_icon;")
            except mysql.connector.Error:
                pass

            sku_img_map = {
                "GAO-ST25": "/static/images/products/gao-st25.svg",
                "KHAU-TRANG-N95": "/static/images/products/khau-trang-n95.svg",
                "SUA-TUOI-1L": "/static/images/products/sua-tuoi.svg",
                "CA-PHE-ROBUSTA": "/static/images/products/ca-phe.svg",
                "COCA-350ML": "/static/images/products/coca.svg",
                "PEPSI_500ML": "/static/images/products/pepsi.svg",
                "REDBULL-TEST": "/static/images/products/redbull.svg",
                "SPRITE-500": "/static/images/products/sprite.svg",
            }
            for sku_code, img_path in sku_img_map.items():
                cur.execute(
                    "UPDATE products SET image_url = %s WHERE sku = %s AND (image_url IS NULL OR image_url = '');",
                    (img_path, sku_code),
                )

            defaults = [
                ("admin", "Quản Trị Viên Kho", "admin@smartstore.vn", "0900000001", "admin123", "admin"),
                ("khachhang", "Nguyễn Văn A", "khachhang@smartstore.vn", "0988776655", "123456", "customer"),
            ]
            for uname, fname, email, phone, raw_pw, role in defaults:
                cur.execute("SELECT id FROM accounts WHERE username = %s;", (uname,))
                if not cur.fetchone():
                    cur.execute("""
                        INSERT INTO accounts (username, full_name, email, phone, password_hash, role)
                        VALUES (%s, %s, %s, %s, %s, %s);
                    """, (uname, fname, email, phone, generate_password_hash(raw_pw), role))
            conn.commit()
            cur.close()
        except Exception as e:
            logger.warning(f"Không thể tự khởi tạo schema bảng accounts trên MySQL: {e}")

    def test_connection(self) -> Tuple[bool, str]:
        if self._detect_and_connect_mysql():
            return True, f"Kết nối MySQL thành công trên cổng {self.mysql_config['port']} (Database: {DB_NAME})!"
        return False, "Không thể kết nối MySQL (hãy đảm bảo XAMPP/Laragon đang chạy MySQL)."

    def get_db_status(self) -> Dict[str, Any]:
        """Kiểm tra trạng thái kết nối CSDL hiện tại (MySQL Primary hoặc SQLite dự phòng)"""
        connected_mysql, message = self.test_connection()
        return {
            "connected_mysql": connected_mysql,
            "backend": "MySQL" if connected_mysql else "SQLite (Dự phòng)",
            "host": self.mysql_config["host"],
            "port": self.mysql_config["port"],
            "database": self.mysql_config["database"],
            "message": message
        }

    def fetch_inventory_data(self) -> pd.DataFrame:
        """Truy vấn dữ liệu lịch sử tồn kho phục vụ mô hình AI dự đoán"""
        query = """
            SELECT 
                p.id AS product_id,
                p.sku,
                p.product_name,
                p.category,
                p.unit,
                p.min_threshold,
                sh.record_timestamp,
                sh.stock_count,
                sh.notes
            FROM products p
            JOIN stock_history sh ON p.id = sh.product_id
            ORDER BY p.id ASC, sh.record_timestamp ASC, sh.id ASC;
        """
        # 1. Thử MySQL trước
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute(query)
                rows = cursor.fetchall()
                cursor.close()
                conn.close()
                if rows:
                    return pd.DataFrame(rows)
            except Exception as e:
                logger.error(f"Lỗi truy vấn MySQL fetch_inventory_data: {e}")

        # 2. Dự phòng SQLite
        conn = self._get_sqlite_conn()
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df

    def fetch_orders_analytics_data(self, days: int = 30) -> pd.DataFrame:
        """Truy vấn dữ liệu đơn hàng trong N ngày gần nhất để AI phân tích mặt hàng bán chạy & xu hướng"""
        cutoff = (datetime.now() - timedelta(days=max(1, int(days)))).strftime("%Y-%m-%d %H:%M:%S")
        query_mysql = """
            SELECT
                o.id AS order_id,
                o.product_id,
                p.sku,
                p.product_name,
                p.category,
                p.unit,
                COALESCE(p.price, 50000) AS price,
                p.min_threshold,
                o.quantity,
                COALESCE(o.total_price, o.quantity * COALESCE(p.price, 50000)) AS total_price,
                o.created_at
            FROM orders o
            JOIN products p ON o.product_id = p.id
            WHERE o.created_at >= %s
            ORDER BY o.created_at ASC;
        """
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute(query_mysql, (cutoff,))
                rows = cursor.fetchall()
                cursor.close()
                conn.close()
                return pd.DataFrame(rows) if rows else pd.DataFrame()
            except Exception as e:
                logger.error(f"Lỗi truy vấn MySQL fetch_orders_analytics_data: {e}")

        query_sqlite = query_mysql.replace("%s", "?")
        sconn = self._get_sqlite_conn()
        df = pd.read_sql_query(query_sqlite, sconn, params=(cutoff,))
        sconn.close()
        return df

    def get_products_with_current_stock(self) -> List[Dict[str, Any]]:
        """Lấy danh sách sản phẩm và lượng tồn mới nhất từ MySQL"""
        query = """
            SELECT 
                p.id,
                p.sku,
                p.product_name,
                p.category,
                p.unit,
                COALESCE(p.price, 50000) AS price,
                COALESCE(p.image_icon, 'fa-box') AS image_icon,
                COALESCE(p.image_url, '') AS image_url,
                p.min_threshold,
                COALESCE(latest_stock.stock_count, 0) AS current_stock,
                latest_stock.record_timestamp AS last_updated
            FROM products p
            LEFT JOIN stock_history latest_stock ON latest_stock.id = (
                SELECT sh.id
                FROM stock_history sh
                WHERE sh.product_id = p.id
                ORDER BY sh.record_timestamp DESC, sh.id DESC
                LIMIT 1
            )
            ORDER BY p.id ASC;
        """
        # 1. MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute(query)
                products = cursor.fetchall()
                cursor.close()
                conn.close()
                return products
            except Exception as e:
                logger.error(f"Lỗi truy vấn sản phẩm MySQL: {e}")

        # 2. SQLite
        conn = self._get_sqlite_conn()
        cursor = conn.cursor()
        cursor.execute(query)
        products = [dict(row) for row in cursor.fetchall()]
        cursor.close()
        conn.close()
        return products

    def add_new_product(self, product_name: str, sku: str, category: str, 
                        unit: str, price: float, initial_stock: int, 
                        min_threshold: int = 10, image_icon: str = 'fa-box',
                        image_url: str = '') -> Tuple[bool, str, Dict[str, Any]]:
        """
        Thêm một mặt hàng mới trực tiếp vào bảng products và stock_history của MySQL
        """
        sku = sku.strip().upper()
        product_name = product_name.strip()
        category = category.strip() or "Khác"
        unit = unit.strip() or "Cái"
        price = float(price)
        initial_stock = int(initial_stock)
        min_threshold = int(min_threshold)
        image_url = (image_url or "").strip() or "/static/images/products/default-product.svg"
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # 1. Ghi vào MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO products (sku, product_name, category, unit, price, image_icon, image_url, min_threshold)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                """, (sku, product_name, category, unit, price, image_icon, image_url, min_threshold))
                new_id = cursor.lastrowid

                # Ghi lịch sử nhập tồn kho ban đầu
                cursor.execute("""
                    INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                    VALUES (%s, %s, %s, %s);
                """, (new_id, now_str, initial_stock, "Khởi tạo mặt hàng mới"))
                conn.commit()
                cursor.close()
                conn.close()

                # Đồng bộ SQLite dự phòng
                try:
                    sconn = self._get_sqlite_conn()
                    scur = sconn.cursor()
                    scur.execute("""
                        INSERT OR REPLACE INTO products (id, sku, product_name, category, unit, price, image_icon, image_url, min_threshold)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """, (new_id, sku, product_name, category, unit, price, image_icon, image_url, min_threshold))
                    scur.execute("""
                        INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                        VALUES (?, ?, ?, ?);
                    """, (new_id, now_str, initial_stock, "Khởi tạo mặt hàng mới"))
                    sconn.commit()
                    sconn.close()
                except Exception:
                    pass

                new_prod = {
                    "id": new_id,
                    "sku": sku,
                    "product_name": product_name,
                    "category": category,
                    "unit": unit,
                    "price": price,
                    "current_stock": initial_stock,
                    "min_threshold": min_threshold,
                    "image_icon": image_icon,
                    "image_url": image_url
                }
                logger.info(f"[MySQL Thêm Sản Phẩm] Thành công ID #{new_id}: {product_name} ({sku}) | Tồn: {initial_stock} {unit}")
                return True, "Thêm mặt hàng mới vào MySQL thành công!", new_prod

            except mysql.connector.Error as err:
                logger.error(f"Lỗi MySQL khi thêm sản phẩm: {err}")
                if "Duplicate entry" in str(err) or err.errno == 1062:
                    return False, f"Mã SKU '{sku}' đã tồn tại trong MySQL! Vui lòng chọn mã khác.", {}
                return False, f"Lỗi MySQL: {err.msg}", {}

        # 2. Fallback SQLite nếu MySQL offline
        sconn = None
        try:
            sconn = self._get_sqlite_conn()
            scur = sconn.cursor()
            scur.execute("""
                INSERT INTO products (sku, product_name, category, unit, price, image_icon, image_url, min_threshold)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, (sku, product_name, category, unit, price, image_icon, image_url, min_threshold))
            new_id = scur.lastrowid
            scur.execute("""
                INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                VALUES (?, ?, ?, ?);
            """, (new_id, now_str, initial_stock, "Khởi tạo mặt hàng mới"))
            sconn.commit()
            return True, "Thêm sản phẩm thành công (SQLite)!", {"id": new_id, "sku": sku, "product_name": product_name, "image_url": image_url}
        except Exception as se:
            if sconn:
                sconn.rollback()
            return False, f"Lỗi: {se}", {}
        finally:
            if sconn:
                sconn.close()

    def update_product_image(self, product_id: int, image_url: str) -> Tuple[bool, str]:
        """Cập nhật URL hình ảnh cho sản phẩm đã tồn tại trong MySQL & SQLite"""
        clean_url = (image_url or "").strip()
        if not clean_url:
            return False, "Vui lòng nhập đường dẫn URL hình ảnh!"

        updated_mysql = False
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("UPDATE products SET image_url = %s WHERE id = %s;", (clean_url, product_id))
                conn.commit()
                affected = cursor.rowcount
                cursor.close()
                conn.close()
                if affected == 0:
                    return False, "Không tìm thấy sản phẩm này trong MySQL!"
                updated_mysql = True
            except Exception as me:
                logger.error(f"Lỗi MySQL update_product_image: {me}")
                return False, f"Lỗi MySQL: {me}"

        sconn = None
        try:
            sconn = self._get_sqlite_conn()
            sconn.execute("UPDATE products SET image_url = ? WHERE id = ?;", (clean_url, product_id))
            sconn.commit()
        except Exception as se:
            if not updated_mysql:
                return False, f"Lỗi cập nhật hình ảnh: {se}"
        finally:
            if sconn:
                sconn.close()

        logger.info(f"[Cập Nhật Ảnh] Product #{product_id} -> {clean_url}")
        return True, "Đã cập nhật hình ảnh sản phẩm thành công!"

    def _ensure_orders_checkout_columns(self):
        """Đảm bảo bảng orders có các cột giao hàng/thanh toán và bảng payment_transactions tồn tại"""
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                for col_def in [
                    ("shipping_address", "VARCHAR(255) DEFAULT ''"),
                    ("payment_method", "VARCHAR(50) DEFAULT 'COD'"),
                    ("payment_code", "VARCHAR(40) DEFAULT ''"),
                    ("payment_status", "VARCHAR(30) DEFAULT 'COD'"),
                ]:
                    try:
                        cursor.execute(f"ALTER TABLE orders ADD COLUMN {col_def[0]} {col_def[1]};")
                    except Exception:
                        pass
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS payment_transactions (
                        payment_code VARCHAR(40) PRIMARY KEY,
                        expected_amount DECIMAL(15, 2) NOT NULL,
                        received_amount DECIMAL(15, 2) DEFAULT 0,
                        bank_tx_id VARCHAR(120) DEFAULT '',
                        status VARCHAR(30) DEFAULT 'PENDING',
                        paid_at DATETIME NULL,
                        created_at DATETIME NOT NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)
                conn.commit()
                cursor.close()
                conn.close()
            except Exception as me:
                logger.debug(f"MySQL _ensure_orders_checkout_columns: {me}")

        try:
            sconn = self._get_sqlite_conn()
            for col_def in [
                ("shipping_address", "TEXT DEFAULT ''"),
                ("payment_method", "TEXT DEFAULT 'COD'"),
                ("payment_code", "TEXT DEFAULT ''"),
                ("payment_status", "TEXT DEFAULT 'COD'"),
            ]:
                try:
                    sconn.execute(f"ALTER TABLE orders ADD COLUMN {col_def[0]} {col_def[1]};")
                except Exception:
                    pass
            sconn.execute("""
                CREATE TABLE IF NOT EXISTS payment_transactions (
                    payment_code TEXT PRIMARY KEY,
                    expected_amount REAL NOT NULL,
                    received_amount REAL DEFAULT 0,
                    bank_tx_id TEXT DEFAULT '',
                    status TEXT DEFAULT 'PENDING',
                    paid_at TEXT NULL,
                    created_at TEXT NOT NULL
                );
            """)
            sconn.commit()
            sconn.close()
        except Exception:
            pass

    def create_customer_order(self, product_id: int, customer_name: str, 
                              customer_phone: str, quantity: int,
                              account_id: Optional[int] = None,
                              shipping_address: str = "",
                              payment_method: str = "COD",
                              payment_code: str = "",
                              payment_status: str = "") -> Tuple[bool, str, Dict[str, Any]]:
        """
        Khách đặt mua trên Web Client -> Ghi đơn vào bảng orders và trừ tồn trong stock_history của MySQL
        """
        self._ensure_orders_checkout_columns()
        products = self.get_products_with_current_stock()
        product = next((p for p in products if p["id"] == product_id), None)

        if not product:
            return False, "Không tìm thấy sản phẩm này trong kho", {}

        current_stock = int(product["current_stock"])
        if quantity <= 0:
            return False, "Số lượng đặt mua phải lớn hơn 0", {}

        if quantity > current_stock:
            return False, f"Kho chỉ còn {current_stock} {product['unit']}, không đủ để giao {quantity} {product['unit']}!", {}

        new_stock = current_stock - quantity
        total_price = float(product["price"]) * quantity
        order_code = f"ORD-{datetime.now().strftime('%Y%m%d%H%M')}-{uuid.uuid4().hex[:4].upper()}"
        final_pay_status = payment_status or ("PENDING" if payment_method == "MB_BANK" else "COD")
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        note = f"Đơn mua #{order_code}: {customer_name} mua {quantity} {product['unit']} ({payment_method})"

        # 1. Ghi vào MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO orders (order_code, account_id, customer_name, customer_phone, shipping_address, payment_method, payment_code, payment_status, product_id, quantity, total_price, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """, (order_code, account_id, customer_name, customer_phone, shipping_address, payment_method, payment_code, final_pay_status, product_id, quantity, total_price, now_str))
                
                cursor.execute("""
                    INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                    VALUES (%s, %s, %s, %s);
                """, (product_id, now_str, new_stock, note))
                conn.commit()
                cursor.close()
                conn.close()

                try:
                    sconn = self._get_sqlite_conn()
                    scur = sconn.cursor()
                    scur.execute("""
                        INSERT INTO orders (order_code, account_id, customer_name, customer_phone, shipping_address, payment_method, payment_code, payment_status, product_id, quantity, total_price, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """, (order_code, account_id, customer_name, customer_phone, shipping_address, payment_method, payment_code, final_pay_status, product_id, quantity, total_price, now_str))
                    scur.execute("""
                        INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                        VALUES (?, ?, ?, ?);
                    """, (product_id, now_str, new_stock, note))
                    sconn.commit()
                    sconn.close()
                except Exception:
                    pass

                order_data = {
                    "order_code": order_code,
                    "account_id": account_id,
                    "customer_name": customer_name,
                    "customer_phone": customer_phone,
                    "shipping_address": shipping_address,
                    "payment_method": payment_method,
                    "payment_code": payment_code,
                    "payment_status": final_pay_status,
                    "product_id": product_id,
                    "product_name": product["product_name"],
                    "sku": product["sku"],
                    "unit": product["unit"],
                    "quantity": quantity,
                    "old_stock": current_stock,
                    "new_stock": new_stock,
                    "total_price": total_price,
                    "created_at": now_str
                }
                logger.info(f"[MySQL Đơn Hàng] {order_code} | {customer_name} mua {quantity} {product['product_name']} | Tồn mới: {new_stock}")
                return True, "Đặt hàng thành công và đã ghi nhận vào MySQL!", order_data

            except Exception as me:
                logger.error(f"Lỗi MySQL khi đặt hàng: {me}")

        # 2. Dự phòng SQLite
        sconn = self._get_sqlite_conn()
        scur = sconn.cursor()
        scur.execute("""
            INSERT INTO orders (order_code, account_id, customer_name, customer_phone, shipping_address, payment_method, payment_code, payment_status, product_id, quantity, total_price, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (order_code, account_id, customer_name, customer_phone, shipping_address, payment_method, payment_code, final_pay_status, product_id, quantity, total_price, now_str))
        scur.execute("""
            INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
            VALUES (?, ?, ?, ?);
        """, (product_id, now_str, new_stock, note))
        sconn.commit()
        sconn.close()

        order_data = {
            "order_code": order_code,
            "account_id": account_id,
            "customer_name": customer_name,
            "customer_phone": customer_phone,
            "shipping_address": shipping_address,
            "payment_method": payment_method,
            "payment_code": payment_code,
            "payment_status": final_pay_status,
            "product_id": product_id,
            "product_name": product["product_name"],
            "sku": product["sku"],
            "unit": product["unit"],
            "quantity": quantity,
            "old_stock": current_stock,
            "new_stock": new_stock,
            "total_price": total_price,
            "created_at": now_str
        }
        return True, "Đặt hàng thành công (SQLite)!", order_data

    def create_cart_checkout(self, items: List[Dict[str, Any]], customer_name: str,
                             customer_phone: str, shipping_address: str,
                             payment_method: str, account_id: Optional[int] = None) -> Tuple[bool, str, Dict[str, Any]]:
        """Thanh toán toàn bộ giỏ hàng gồm nhiều sản phẩm cùng lúc, sinh mã thanh toán tự động"""
        if not items:
            return False, "Giỏ hàng đang trống!", {}

        self._ensure_orders_checkout_columns()
        products = {int(p["id"]): p for p in self.get_products_with_current_stock()}
        merged_qty: Dict[int, int] = {}
        for item in items:
            try:
                pid = int(item.get("product_id"))
                qty = int(item.get("quantity", 0))
            except (TypeError, ValueError):
                return False, "Dữ liệu sản phẩm trong giỏ hàng không hợp lệ!", {}
            if qty <= 0:
                return False, "Số lượng sản phẩm phải lớn hơn 0!", {}
            merged_qty[pid] = merged_qty.get(pid, 0) + qty

        for pid, qty in merged_qty.items():
            prod = products.get(pid)
            if not prod:
                return False, f"Sản phẩm #{pid} không tồn tại trong kho!", {}
            cur = int(prod["current_stock"])
            if qty > cur:
                return False, f"'{prod['product_name']}' chỉ còn {cur} {prod['unit']}, không đủ {qty}!", {}

        payment_code = f"SM{datetime.now().strftime('%y%m%d%H%M')}{uuid.uuid4().hex[:4].upper()}"
        pay_status = "PENDING" if payment_method == "MB_BANK" else "COD"

        orders_created = []
        total_amount = 0.0
        for pid, qty in merged_qty.items():
            ok, msg, order_data = self.create_customer_order(
                product_id=pid,
                customer_name=customer_name,
                customer_phone=customer_phone,
                quantity=qty,
                account_id=account_id,
                shipping_address=shipping_address,
                payment_method=payment_method,
                payment_code=payment_code,
                payment_status=pay_status
            )
            if not ok:
                return False, msg, {}
            orders_created.append(order_data)
            total_amount += float(order_data.get("total_price") or 0)

        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO payment_transactions (payment_code, expected_amount, status, created_at)
                    VALUES (%s, %s, %s, %s);
                """, (payment_code, total_amount, pay_status, now_str))
                conn.commit()
                cur.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL lưu payment_transactions: {me}")

        try:
            sconn = self._get_sqlite_conn()
            sconn.execute("""
                INSERT OR REPLACE INTO payment_transactions (payment_code, expected_amount, status, created_at)
                VALUES (?, ?, ?, ?);
            """, (payment_code, total_amount, pay_status, now_str))
            sconn.commit()
            sconn.close()
        except Exception:
            pass

        return True, "Đặt hàng từ giỏ hàng thành công!", {
            "orders": orders_created,
            "total_amount": total_amount,
            "payment_method": payment_method,
            "payment_code": payment_code,
            "payment_status": pay_status,
            "shipping_address": shipping_address,
            "product_ids": list(merged_qty.keys())
        }

    def get_payment_status(self, payment_code: str) -> Optional[Dict[str, Any]]:
        """Kiểm tra trạng thái thanh toán theo mã thanh toán (dùng cho polling tự động trên Web Client)"""
        code = (payment_code or "").strip().upper()
        if not code:
            return None
        self._ensure_orders_checkout_columns()

        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT * FROM payment_transactions WHERE payment_code = %s LIMIT 1;", (code,))
                row = cur.fetchone()
                cur.close()
                conn.close()
                if row:
                    row["expected_amount"] = float(row.get("expected_amount") or 0)
                    row["received_amount"] = float(row.get("received_amount") or 0)
                    if isinstance(row.get("paid_at"), datetime):
                        row["paid_at"] = row["paid_at"].strftime("%d/%m/%Y %H:%M:%S")
                    if isinstance(row.get("created_at"), datetime):
                        row["created_at"] = row["created_at"].strftime("%d/%m/%Y %H:%M:%S")
                    return row
            except Exception as me:
                logger.error(f"Lỗi MySQL get_payment_status: {me}")

        sconn = self._get_sqlite_conn()
        srow = sconn.execute("SELECT * FROM payment_transactions WHERE payment_code = ? LIMIT 1;", (code,)).fetchone()
        sconn.close()
        return dict(srow) if srow else None

    def process_bank_transfer_webhook(self, content: str, received_amount: float,
                                      bank_tx_id: str = "") -> Tuple[bool, str, Dict[str, Any]]:
        """
        Tự động đối soát biến động số dư từ Webhook ngân hàng (SePay / Casso):
        - Trích xuất mã thanh toán SM... từ nội dung chuyển khoản.
        - So khớp đúng số tiền expected_amount.
        - Tự động cập nhật PAID cho payment_transactions và orders.
        """
        import re
        self._ensure_orders_checkout_columns()
        raw_text = str(content or "").upper()
        match = re.search(r"SM\d{6,10}[A-Z0-9]{4}", raw_text)
        if not match:
            return False, "Không tìm thấy mã thanh toán SmartStore (SM...) trong nội dung chuyển khoản.", {}

        payment_code = match.group(0)
        tx = self.get_payment_status(payment_code)
        if not tx:
            return False, f"Không tìm thấy giao dịch chờ thanh toán với mã {payment_code}.", {}

        if tx.get("status") == "PAID":
            return True, f"Giao dịch {payment_code} đã được xác nhận thanh toán trước đó.", tx

        expected = float(tx.get("expected_amount") or 0)
        received = float(received_amount or 0)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if received >= expected and expected > 0:
            new_status = "PAID"
            paid_at_val = now_str
            msg = f"Đã xác nhận tự động thanh toán đủ {received:,.0f} đ cho mã {payment_code}!"
        else:
            new_status = "UNDERPAID"
            paid_at_val = None
            msg = f"Số tiền chuyển ({received:,.0f} đ) chưa đủ so với đơn hàng ({expected:,.0f} đ)!"

        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cur = conn.cursor()
                cur.execute("""
                    UPDATE payment_transactions
                    SET received_amount = %s, bank_tx_id = %s, status = %s, paid_at = %s
                    WHERE payment_code = %s;
                """, (received, str(bank_tx_id or "")[:120], new_status, paid_at_val, payment_code))
                cur.execute("""
                    UPDATE orders SET payment_status = %s WHERE payment_code = %s;
                """, (new_status, payment_code))
                conn.commit()
                cur.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL process_bank_transfer_webhook: {me}")

        try:
            sconn = self._get_sqlite_conn()
            sconn.execute("""
                UPDATE payment_transactions
                SET received_amount = ?, bank_tx_id = ?, status = ?, paid_at = ?
                WHERE payment_code = ?;
            """, (received, str(bank_tx_id or "")[:120], new_status, paid_at_val, payment_code))
            sconn.execute("UPDATE orders SET payment_status = ? WHERE payment_code = ?;", (new_status, payment_code))
            sconn.commit()
            sconn.close()
        except Exception:
            pass

        logger.info(f"[Bank Webhook] {payment_code} | expected={expected} | received={received} | status={new_status} | tx={bank_tx_id}")
        return True, msg, {
            "payment_code": payment_code,
            "expected_amount": expected,
            "received_amount": received,
            "status": new_status,
            "bank_tx_id": bank_tx_id
        }
        scur.execute("""
            INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
            VALUES (?, ?, ?, ?);
        """, (product_id, now_str, new_stock, note))
        sconn.commit()
        sconn.close()
        order_data = {
            "order_code": order_code, "customer_name": customer_name,
            "product_id": product_id, "product_name": product["product_name"],
            "quantity": quantity, "old_stock": current_stock, "new_stock": new_stock,
            "unit": product["unit"], "total_price": total_price, "created_at": now_str
        }
        return True, "Đặt hàng thành công!", order_data

    def update_inventory_manual(self, product_id: int, new_stock: int, notes: str = "Kiểm kê định kỳ") -> bool:
        """Cập nhật tồn kho khi kiểm kê trực tiếp vào bảng stock_history trong MySQL"""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # 1. MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                    VALUES (%s, %s, %s, %s);
                """, (product_id, now_str, new_stock, notes))
                conn.commit()
                cursor.close()
                conn.close()

                # Đồng bộ SQLite
                try:
                    sconn = self._get_sqlite_conn()
                    scur = sconn.cursor()
                    scur.execute("""
                        INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                        VALUES (?, ?, ?, ?);
                    """, (product_id, now_str, new_stock, notes))
                    sconn.commit()
                    sconn.close()
                except Exception:
                    pass

                logger.info(f"[MySQL Kiểm Kê] Product #{product_id} cập nhật tồn mới = {new_stock} ({notes})")
                return True
            except Exception as me:
                logger.error(f"Lỗi MySQL kiểm kê: {me}")

        # 2. SQLite
        sconn = self._get_sqlite_conn()
        scur = sconn.cursor()
        scur.execute("""
            INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
            VALUES (?, ?, ?, ?);
        """, (product_id, now_str, new_stock, notes))
        sconn.commit()
        sconn.close()
        return True

    def restock_product(self, product_id: int, add_quantity: int,
                        notes: str = "Nhập bổ sung hàng vào kho") -> Tuple[bool, str, Dict[str, Any]]:
        """
        Bổ sung thêm số lượng hàng cho sản phẩm (đặc biệt các mặt hàng đã hết hoặc sắp hết)
        bằng cách cộng dồn vào tồn kho hiện tại và ghi nhận vào bảng stock_history.
        """
        if add_quantity <= 0:
            return False, "Số lượng bổ sung phải lớn hơn 0", {}

        products = self.get_products_with_current_stock()
        product = next((p for p in products if p["id"] == product_id), None)
        if not product:
            return False, "Không tìm thấy sản phẩm này trong kho", {}

        old_stock = int(product.get("current_stock") or 0)
        new_stock = old_stock + int(add_quantity)
        unit = product.get("unit") or "Cái"
        clean_notes = (notes or "Nhập bổ sung hàng vào kho").strip()
        full_note = f"{clean_notes} (+{add_quantity} {unit})"
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        storage_used = "SQLite"
        # 1. MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                    VALUES (%s, %s, %s, %s);
                """, (product_id, now_str, new_stock, full_note))
                conn.commit()
                cursor.close()
                conn.close()
                storage_used = "MySQL"
            except Exception as me:
                logger.error(f"Lỗi MySQL khi bổ sung hàng: {me}")

        # 2. Ghi/đồng bộ SQLite dự phòng
        try:
            sconn = self._get_sqlite_conn()
            scur = sconn.cursor()
            scur.execute("""
                INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                VALUES (?, ?, ?, ?);
            """, (product_id, now_str, new_stock, full_note))
            sconn.commit()
            sconn.close()
        except Exception as se:
            if storage_used != "MySQL":
                return False, f"Lỗi khi bổ sung hàng: {se}", {}

        restock_data = {
            "product_id": product_id,
            "product_name": product["product_name"],
            "sku": product["sku"],
            "unit": unit,
            "old_stock": old_stock,
            "added_quantity": int(add_quantity),
            "new_stock": new_stock,
            "notes": full_note,
            "storage": storage_used,
            "updated_at": now_str
        }
        logger.info(
            f"[{storage_used} Bổ Sung] Product #{product_id} ({product['sku']}): "
            f"+{add_quantity} {unit} | {old_stock} -> {new_stock}"
        )
        suffix = " vào MySQL" if storage_used == "MySQL" else ""
        return True, f"Đã bổ sung +{add_quantity} {unit} cho '{product['product_name']}'{suffix}!", restock_data

    def get_total_orders_count(self) -> int:
        """Đếm tổng số đơn hàng thực tế trong bảng orders"""
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM orders;")
                total = int(cursor.fetchone()[0] or 0)
                cursor.close()
                conn.close()
                return total
            except Exception as e:
                logger.error(f"Lỗi MySQL get_total_orders_count: {e}")

        sconn = self._get_sqlite_conn()
        row = sconn.execute("SELECT COUNT(*) FROM orders;").fetchone()
        sconn.close()
        return int(row[0] or 0) if row else 0

    def get_recent_orders(self, limit: int = 25) -> List[Dict[str, Any]]:
        """Lấy danh sách các đơn hàng gần nhất từ bảng orders trong MySQL"""
        self._ensure_orders_checkout_columns()
        query = """
            SELECT 
                o.id,
                o.order_code,
                o.customer_name,
                o.customer_phone,
                o.payment_method,
                o.payment_code,
                o.payment_status,
                o.quantity,
                o.total_price,
                o.created_at,
                p.product_name,
                p.sku,
                p.unit
            FROM orders o
            JOIN products p ON o.product_id = p.id
            ORDER BY o.created_at DESC
            LIMIT %s;
        """
        # 1. MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute(query, (limit,))
                orders = cursor.fetchall()
                cursor.close()
                conn.close()
                for o in orders:
                    if isinstance(o.get('created_at'), datetime):
                        o['created_at'] = o['created_at'].strftime('%d/%m/%Y %H:%M')
                    if o.get('total_price') is not None:
                        o['total_price'] = float(o['total_price'])
                return orders
            except Exception as me:
                logger.error(f"Lỗi MySQL get_recent_orders: {me}")

        # 2. SQLite
        sconn = self._get_sqlite_conn()
        scur = sconn.cursor()
        scur.execute("""
            SELECT 
                o.id, o.order_code, o.customer_name, o.customer_phone,
                o.payment_method, o.payment_code, o.payment_status,
                o.quantity, o.total_price, o.created_at,
                p.product_name, p.sku, p.unit
            FROM orders o
            JOIN products p ON o.product_id = p.id
            ORDER BY o.created_at DESC LIMIT ?;
        """, (limit,))
        orders = [dict(row) for row in scur.fetchall()]
        sconn.close()
        return orders

    def log_alert_sent(self, product_id: int, burn_rate: float, days_remaining: float,
                       http_status_code: int, telegram_message_id: Optional[str] = None) -> bool:
        """Ghi nhận cảnh báo API trực tiếp vào bảng alert_logs trong MySQL"""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # 1. MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO alert_logs 
                    (product_id, predicted_burn_rate, days_remaining, http_status_code, telegram_message_id, status, created_at)
                    VALUES (%s, %s, %s, %s, %s, 'SENT', %s);
                """, (product_id, burn_rate, days_remaining, http_status_code, str(telegram_message_id), now_str))
                conn.commit()
                cursor.close()
                conn.close()
                return True
            except Exception as me:
                logger.error(f"Lỗi MySQL log_alert_sent: {me}")

        # 2. SQLite
        sconn = self._get_sqlite_conn()
        scur = sconn.cursor()
        scur.execute("""
            INSERT INTO alert_logs 
            (product_id, predicted_burn_rate, days_remaining, http_status_code, telegram_message_id, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'SENT', ?);
        """, (product_id, burn_rate, days_remaining, http_status_code, str(telegram_message_id), now_str))
        sconn.commit()
        sconn.close()
        return True

    def acknowledge_alert(self, message_id: str, acknowledged_by: str = "Admin",
                          product_id: Optional[int] = None,
                          status: str = "ACKNOWLEDGED") -> bool:
        """Cập nhật trạng thái đã xem cảnh báo hoặc đã tạo phiếu nhập khi bấm nút Telegram"""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        safe_status = status if status in ("ACKNOWLEDGED", "RESTOCKED") else "ACKNOWLEDGED"

        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE alert_logs 
                    SET status = %s, acknowledged_by = %s, acknowledged_at = %s
                    WHERE telegram_message_id = %s;
                """, (safe_status, acknowledged_by, now_str, str(message_id)))
                if cursor.rowcount == 0 and product_id is not None:
                    cursor.execute("""
                        UPDATE alert_logs 
                        SET status = %s, acknowledged_by = %s, acknowledged_at = %s
                        WHERE product_id = %s
                        ORDER BY id DESC LIMIT 1;
                    """, (safe_status, acknowledged_by, now_str, int(product_id)))
                    if cursor.rowcount == 0:
                        cursor.execute("""
                            INSERT INTO alert_logs 
                            (product_id, predicted_burn_rate, days_remaining, http_status_code, telegram_message_id, status, acknowledged_by, acknowledged_at, created_at)
                            VALUES (%s, 0, 0, 200, %s, %s, %s, %s, %s);
                        """, (int(product_id), str(message_id), safe_status, acknowledged_by, now_str, now_str))
                conn.commit()
                cursor.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL acknowledge_alert: {me}")

        sconn = None
        try:
            sconn = self._get_sqlite_conn()
            scur = sconn.cursor()
            scur.execute("""
                UPDATE alert_logs 
                SET status = ?, acknowledged_by = ?, acknowledged_at = ?
                WHERE telegram_message_id = ?;
            """, (safe_status, acknowledged_by, now_str, str(message_id)))
            if scur.rowcount == 0 and product_id is not None:
                scur.execute("""
                    UPDATE alert_logs
                    SET status = ?, acknowledged_by = ?, acknowledged_at = ?
                    WHERE id = (SELECT id FROM alert_logs WHERE product_id = ? ORDER BY id DESC LIMIT 1);
                """, (safe_status, acknowledged_by, now_str, int(product_id)))
                if scur.rowcount == 0:
                    scur.execute("""
                        INSERT INTO alert_logs 
                        (product_id, predicted_burn_rate, days_remaining, http_status_code, telegram_message_id, status, acknowledged_by, acknowledged_at, created_at)
                        VALUES (?, 0, 0, 200, ?, ?, ?, ?, ?);
                    """, (int(product_id), str(message_id), safe_status, acknowledged_by, now_str, now_str))
            sconn.commit()
        finally:
            if sconn:
                sconn.close()
        return True

    def get_recent_alerts(self, limit: int = 25) -> List[Dict[str, Any]]:
        """Lấy danh sách nhật ký cảnh báo Telegram và phản hồi xác nhận/nhập hàng mới nhất"""
        query = """
            SELECT
                a.id,
                a.product_id,
                a.predicted_burn_rate,
                a.days_remaining,
                a.http_status_code,
                a.telegram_message_id,
                a.status,
                a.acknowledged_by,
                a.acknowledged_at,
                a.created_at,
                p.product_name,
                p.sku,
                p.unit
            FROM alert_logs a
            JOIN products p ON a.product_id = p.id
            ORDER BY COALESCE(a.acknowledged_at, a.created_at) DESC, a.id DESC
            LIMIT %s;
        """
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute(query, (limit,))
                rows = cursor.fetchall()
                cursor.close()
                conn.close()
                for r in rows:
                    for col in ("created_at", "acknowledged_at"):
                        if isinstance(r.get(col), datetime):
                            r[col] = r[col].strftime("%d/%m/%Y %H:%M:%S")
                    for col in ("predicted_burn_rate", "days_remaining"):
                        if r.get(col) is not None:
                            r[col] = float(r[col])
                return rows
            except Exception as me:
                logger.error(f"Lỗi MySQL get_recent_alerts: {me}")

        sconn = self._get_sqlite_conn()
        scur = sconn.cursor()
        scur.execute(query.replace("%s", "?"), (limit,))
        rows = [dict(r) for r in scur.fetchall()]
        sconn.close()
        return rows

    # ====================================================================
    # PHIẾU NHẬP HÀNG TỪ TELEGRAM CHỜ WEB ADMIN XÁC NHẬN & ĐỒNG BỘ
    # ====================================================================

    def create_restock_request(self, product_id: int, quantity: int, notes: str,
                               requested_by: str, telegram_chat_id: str = "",
                               telegram_message_id: str = "") -> Tuple[bool, str, Dict[str, Any]]:
        """Tạo phiếu nhập hàng trạng thái PENDING từ Telegram (chờ Web Admin xác nhận mới cộng kho)"""
        if quantity <= 0:
            return False, "Số lượng nhập phải lớn hơn 0!", {}

        products = self.get_products_with_current_stock()
        prod = next((p for p in products if p["id"] == int(product_id)), None)
        if not prod:
            return False, "Không tìm thấy sản phẩm!", {}

        req_code = f"PN-{datetime.now().strftime('%Y%m%d%H%M')}-{uuid.uuid4().hex[:4].upper()}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_notes = (notes or "Phiếu nhập hàng từ Telegram").strip()
        new_id = None

        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO restock_requests
                    (request_code, product_id, quantity, notes, requested_by, telegram_chat_id, telegram_message_id, status, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'PENDING', %s);
                """, (req_code, int(product_id), int(quantity), clean_notes, requested_by, str(telegram_chat_id), str(telegram_message_id), now_str))
                new_id = cursor.lastrowid
                conn.commit()
                cursor.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL create_restock_request: {me}")

        sconn = None
        try:
            sconn = self._get_sqlite_conn()
            if new_id is not None:
                sconn.execute("""
                    INSERT OR REPLACE INTO restock_requests
                    (id, request_code, product_id, quantity, notes, requested_by, telegram_chat_id, telegram_message_id, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?);
                """, (new_id, req_code, int(product_id), int(quantity), clean_notes, requested_by, str(telegram_chat_id), str(telegram_message_id), now_str))
            else:
                cur = sconn.execute("""
                    INSERT INTO restock_requests
                    (request_code, product_id, quantity, notes, requested_by, telegram_chat_id, telegram_message_id, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?);
                """, (req_code, int(product_id), int(quantity), clean_notes, requested_by, str(telegram_chat_id), str(telegram_message_id), now_str))
                new_id = cur.lastrowid
            sconn.commit()
        finally:
            if sconn:
                sconn.close()

        req_data = {
            "id": new_id,
            "request_code": req_code,
            "product_id": int(product_id),
            "product_name": prod["product_name"],
            "sku": prod["sku"],
            "unit": prod["unit"],
            "current_stock": int(prod["current_stock"]),
            "quantity": int(quantity),
            "notes": clean_notes,
            "requested_by": requested_by,
            "status": "PENDING",
            "created_at": now_str
        }
        logger.info(f"[Telegram Phiếu Nhập] Tạo phiếu chờ duyệt {req_code}: +{quantity} {prod['unit']} {prod['sku']} (bởi {requested_by})")
        return True, f"Đã tạo phiếu nhập {req_code} chờ Web Admin xác nhận!", req_data

    def get_restock_requests(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Lấy danh sách phiếu nhập hàng từ Telegram (ưu tiên PENDING lên đầu)"""
        query = """
            SELECT
                r.id, r.request_code, r.product_id, r.quantity, r.notes,
                r.requested_by, r.telegram_chat_id, r.telegram_message_id,
                r.status, r.approved_by, r.approved_at, r.created_at,
                p.product_name, p.sku, p.unit,
                COALESCE(latest_stock.stock_count, 0) AS current_stock
            FROM restock_requests r
            JOIN products p ON r.product_id = p.id
            LEFT JOIN stock_history latest_stock ON latest_stock.id = (
                SELECT sh.id FROM stock_history sh
                WHERE sh.product_id = p.id
                ORDER BY sh.record_timestamp DESC, sh.id DESC LIMIT 1
            )
            ORDER BY CASE WHEN r.status = 'PENDING' THEN 0 ELSE 1 END, r.created_at DESC, r.id DESC
            LIMIT %s;
        """
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute(query, (limit,))
                rows = cursor.fetchall()
                cursor.close()
                conn.close()
                for r in rows:
                    for col in ("created_at", "approved_at"):
                        if isinstance(r.get(col), datetime):
                            r[col] = r[col].strftime("%d/%m/%Y %H:%M:%S")
                    r["quantity"] = int(r.get("quantity") or 0)
                    r["current_stock"] = int(r.get("current_stock") or 0)
                return rows
            except Exception as me:
                logger.error(f"Lỗi MySQL get_restock_requests: {me}")

        sconn = self._get_sqlite_conn()
        scur = sconn.cursor()
        scur.execute(query.replace("%s", "?"), (limit,))
        rows = [dict(r) for r in scur.fetchall()]
        sconn.close()
        return rows

    def approve_restock_request(self, request_id: int, approved_by: str = "Admin") -> Tuple[bool, str, Dict[str, Any]]:
        """Web Admin bấm xác nhận phiếu nhập từ Telegram -> cộng tồn kho & đồng bộ"""
        row = None
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT * FROM restock_requests WHERE id = %s LIMIT 1;", (int(request_id),))
                row = cur.fetchone()
                cur.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL approve_restock_request: {me}")

        if row is None:
            sconn = self._get_sqlite_conn()
            srow = sconn.execute("SELECT * FROM restock_requests WHERE id = ? LIMIT 1;", (int(request_id),)).fetchone()
            row = dict(srow) if srow else None
            sconn.close()

        if not row:
            return False, "Không tìm thấy phiếu nhập hàng này!", {}
        if row.get("status") != "PENDING":
            return False, f"Phiếu nhập {row.get('request_code')} đã được xử lý trước đó ({row.get('status')}).", {}

        note_text = f"Duyệt phiếu {row['request_code']} (Telegram: {row['requested_by']}) - {row.get('notes') or ''}".strip(" -")
        ok, msg, restock_data = self.restock_product(
            product_id=int(row["product_id"]),
            add_quantity=int(row["quantity"]),
            notes=note_text
        )
        if not ok:
            return False, msg, {}

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cur = conn.cursor()
                cur.execute("""
                    UPDATE restock_requests
                    SET status = 'APPROVED', approved_by = %s, approved_at = %s
                    WHERE id = %s;
                """, (approved_by, now_str, int(request_id)))
                conn.commit()
                cur.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi cập nhật APPROVED MySQL: {me}")

        sconn = None
        try:
            sconn = self._get_sqlite_conn()
            sconn.execute("""
                UPDATE restock_requests
                SET status = 'APPROVED', approved_by = ?, approved_at = ?
                WHERE id = ?;
            """, (approved_by, now_str, int(request_id)))
            sconn.commit()
        finally:
            if sconn:
                sconn.close()

        # Cập nhật trạng thái alert_logs liên quan thành RESTOCKED
        self.acknowledge_alert(
            message_id=str(row.get("telegram_message_id") or ""),
            acknowledged_by=f"{row['requested_by']} (+{row['quantity']} {restock_data.get('unit', '')})",
            product_id=int(row["product_id"]),
            status="RESTOCKED"
        )

        restock_data["request_code"] = row["request_code"]
        restock_data["telegram_chat_id"] = row.get("telegram_chat_id") or ""
        restock_data["requested_by"] = row["requested_by"]
        logger.info(f"[Admin Duyệt Phiếu] {row['request_code']} được '{approved_by}' xác nhận -> Đồng bộ kho +{row['quantity']}!")
        return True, f"Đã xác nhận phiếu {row['request_code']} và đồng bộ tồn kho!", restock_data

    def reject_restock_request(self, request_id: int, rejected_by: str = "Admin") -> Tuple[bool, str, Dict[str, Any]]:
        """Web Admin từ chối phiếu nhập hàng từ Telegram"""
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        row = None
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cur = conn.cursor(dictionary=True)
                cur.execute("SELECT * FROM restock_requests WHERE id = %s LIMIT 1;", (int(request_id),))
                row = cur.fetchone()
                if row and row.get("status") == "PENDING":
                    cur.execute("UPDATE restock_requests SET status = 'REJECTED', approved_by = %s, approved_at = %s WHERE id = %s;", (rejected_by, now_str, int(request_id)))
                    conn.commit()
                cur.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL reject_restock_request: {me}")

        sconn = None
        try:
            sconn = self._get_sqlite_conn()
            if not row:
                srow = sconn.execute("SELECT * FROM restock_requests WHERE id = ? LIMIT 1;", (int(request_id),)).fetchone()
                row = dict(srow) if srow else None
            if row and row.get("status") == "PENDING":
                sconn.execute("UPDATE restock_requests SET status = 'REJECTED', approved_by = ?, approved_at = ? WHERE id = ?;", (rejected_by, now_str, int(request_id)))
                sconn.commit()
        finally:
            if sconn:
                sconn.close()

        if not row:
            return False, "Không tìm thấy phiếu nhập!", {}
        if row.get("status") != "PENDING":
            return False, f"Phiếu đã ở trạng thái {row.get('status')}.", {}
        return True, f"Đã từ chối phiếu nhập {row['request_code']}.", dict(row)

    # ====================================================================
    # QUẢN LÝ TÀI KHOẢN, ĐĂNG KÝ, ĐĂNG NHẬP, PHÂN QUYỀN & QUÊN MẬT KHẨU
    # ====================================================================

    def _sanitize_account(self, row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": int(row["id"]),
            "username": str(row["username"]),
            "full_name": str(row["full_name"]),
            "email": str(row.get("email") or ""),
            "phone": str(row.get("phone") or ""),
            "role": str(row.get("role") or "customer")
        }

    def _ensure_registration_otps_mysql(self, cursor):
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS registration_otps (
                email VARCHAR(150) PRIMARY KEY,
                otp_code VARCHAR(16) NOT NULL,
                expires_at DATETIME NOT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """)

    def _ensure_registration_otps_sqlite(self, sconn):
        sconn.execute("""
            CREATE TABLE IF NOT EXISTS registration_otps (
                email TEXT PRIMARY KEY,
                otp_code TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
        """)

    def create_registration_otp(self, email: str, username: str = "") -> Tuple[bool, str, Dict[str, Any]]:
        """Tạo và lưu mã OTP xác thực Gmail trước khi hoàn tất đăng ký tài khoản."""
        clean_email = (email or "").strip().lower()
        clean_username = (username or "").strip().lower()
        if not clean_email or "@" not in clean_email or "." not in clean_email.split("@", 1)[-1]:
            return False, "Vui lòng nhập địa chỉ Gmail/Email hợp lệ!", {}

        # Kiểm tra tài khoản/email đã tồn tại chưa
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                self._ensure_registration_otps_mysql(cursor)
                if clean_username:
                    cursor.execute("SELECT id, username, email FROM accounts WHERE LOWER(username) = %s OR LOWER(email) = %s LIMIT 1;", (clean_username, clean_email))
                else:
                    cursor.execute("SELECT id, username, email FROM accounts WHERE LOWER(email) = %s LIMIT 1;", (clean_email,))
                existing = cursor.fetchone()
                if existing:
                    cursor.close()
                    conn.close()
                    return False, "Tên đăng nhập hoặc Gmail này đã được đăng ký!", {}
                otp = f"{random.randint(100000, 999999)}"
                expires_str = (datetime.now() + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
                cursor.execute("""
                    INSERT INTO registration_otps (email, otp_code, expires_at)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE otp_code = VALUES(otp_code), expires_at = VALUES(expires_at);
                """, (clean_email, otp, expires_str))
                conn.commit()
                cursor.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL create_registration_otp: {me}")
                return False, f"Lỗi cơ sở dữ liệu: {me}", {}
        else:
            otp = f"{random.randint(100000, 999999)}"
            expires_str = (datetime.now() + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")

        sconn = self._get_sqlite_conn()
        self._ensure_registration_otps_sqlite(sconn)
        if not self._detect_and_connect_mysql():
            existing_sql = sconn.execute(
                "SELECT id FROM accounts WHERE LOWER(email) = ? OR (? != '' AND LOWER(username) = ?) LIMIT 1;",
                (clean_email, clean_username, clean_username)
            ).fetchone()
            if existing_sql:
                sconn.close()
                return False, "Tên đăng nhập hoặc Gmail này đã được đăng ký!", {}
        sconn.execute("INSERT OR REPLACE INTO registration_otps (email, otp_code, expires_at) VALUES (?, ?, ?);", (clean_email, otp, expires_str))
        sconn.commit()
        sconn.close()

        return True, "Đã tạo mã OTP xác thực đăng ký.", {
            "email": clean_email,
            "display_name": clean_username or clean_email.split("@", 1)[0],
            "otp": otp
        }

    def verify_registration_otp(self, email: str, otp_code: str) -> Tuple[bool, str]:
        """Kiểm tra mã OTP xác thực Gmail khi đăng ký tài khoản."""
        clean_email = (email or "").strip().lower()
        code = (otp_code or "").strip()
        if not clean_email or not code:
            return False, "Vui lòng nhấn 'Gửi mã OTP' và nhập mã OTP nhận từ Gmail!"

        row = None
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                self._ensure_registration_otps_mysql(cursor)
                cursor.execute("SELECT otp_code, expires_at FROM registration_otps WHERE email = %s LIMIT 1;", (clean_email,))
                row = cursor.fetchone()
                cursor.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL verify_registration_otp: {me}")

        if not row:
            sconn = self._get_sqlite_conn()
            self._ensure_registration_otps_sqlite(sconn)
            srow = sconn.execute("SELECT otp_code, expires_at FROM registration_otps WHERE email = ? LIMIT 1;", (clean_email,)).fetchone()
            sconn.close()
            row = dict(srow) if srow else None

        if not row:
            return False, "Bạn chưa yêu cầu mã OTP cho Gmail này! Hãy bấm 'Gửi mã OTP' trước."
        if str(row.get("otp_code") or "") != code:
            return False, "Mã OTP xác thực Gmail không đúng!"

        exp = row.get("expires_at")
        if isinstance(exp, datetime):
            if exp < datetime.now():
                return False, "Mã OTP đã hết hạn! Vui lòng gửi lại mã mới."
        elif exp:
            try:
                if datetime.strptime(str(exp), "%Y-%m-%d %H:%M:%S") < datetime.now():
                    return False, "Mã OTP đã hết hạn! Vui lòng gửi lại mã mới."
            except ValueError:
                pass
        return True, "Mã OTP hợp lệ."

    def consume_registration_otp(self, email: str) -> None:
        """Xóa mã OTP đăng ký sau khi đã tạo tài khoản thành công."""
        clean_email = (email or "").strip().lower()
        if not clean_email:
            return
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("DELETE FROM registration_otps WHERE email = %s;", (clean_email,))
                conn.commit()
                cursor.close()
                conn.close()
            except Exception:
                pass
        try:
            sconn = self._get_sqlite_conn()
            sconn.execute("DELETE FROM registration_otps WHERE email = ?;", (clean_email,))
            sconn.commit()
            sconn.close()
        except Exception:
            pass

    def register_account(self, username: str, full_name: str, email: str,
                         phone: str, password: str, role: str = "customer") -> Tuple[bool, str, Dict[str, Any]]:
        """Đăng ký tài khoản mới vào bảng accounts (mặc định phân quyền customer)"""
        username = username.strip().lower()
        full_name = full_name.strip()
        email = email.strip().lower() if email else None
        phone = phone.strip()
        safe_role = role if role in ("customer", "admin") else "customer"
        pw_hash = generate_password_hash(password)

        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT id FROM accounts WHERE username = %s OR (email IS NOT NULL AND email = %s);", (username, email))
                if cursor.fetchone():
                    cursor.close()
                    conn.close()
                    return False, "Tên đăng nhập hoặc Email đã tồn tại trong hệ thống!", {}

                cursor.execute("""
                    INSERT INTO accounts (username, full_name, email, phone, password_hash, role)
                    VALUES (%s, %s, %s, %s, %s, %s);
                """, (username, full_name, email, phone, pw_hash, safe_role))
                new_id = cursor.lastrowid
                conn.commit()
                cursor.close()
                conn.close()

                # Đồng bộ sang SQLite
                try:
                    sconn = self._get_sqlite_conn()
                    sconn.execute("""
                        INSERT OR REPLACE INTO accounts (id, username, full_name, email, phone, password_hash, role)
                        VALUES (?, ?, ?, ?, ?, ?, ?);
                    """, (new_id, username, full_name, email, phone, pw_hash, safe_role))
                    sconn.commit()
                    sconn.close()
                except Exception:
                    pass

                acc = {"id": new_id, "username": username, "full_name": full_name, "email": email or "", "phone": phone, "role": safe_role}
                logger.info(f"[MySQL Đăng Ký] Tạo tài khoản '{username}' (role={safe_role}) thành công.")
                return True, "Đăng ký tài khoản thành công!", acc
            except Exception as me:
                logger.error(f"Lỗi MySQL register_account: {me}")
                return False, f"Lỗi cơ sở dữ liệu: {me}", {}

        # Fallback SQLite
        try:
            sconn = self._get_sqlite_conn()
            existing = sconn.execute("SELECT id FROM accounts WHERE username = ? OR (email IS NOT NULL AND email = ?);", (username, email)).fetchone()
            if existing:
                sconn.close()
                return False, "Tên đăng nhập hoặc Email đã tồn tại!", {}

            cur = sconn.execute("""
                INSERT INTO accounts (username, full_name, email, phone, password_hash, role)
                VALUES (?, ?, ?, ?, ?, ?);
            """, (username, full_name, email, phone, pw_hash, safe_role))
            new_id = cur.lastrowid
            sconn.commit()
            sconn.close()
            acc = {"id": new_id, "username": username, "full_name": full_name, "email": email or "", "phone": phone, "role": safe_role}
            logger.info(f"[SQLite Đăng Ký] Tạo tài khoản '{username}' (role={safe_role}) thành công.")
            return True, "Đăng ký tài khoản thành công!", acc
        except Exception as se:
            return False, f"Lỗi đăng ký: {se}", {}

    def authenticate_account(self, username_or_email: str, password: str) -> Tuple[bool, str, Dict[str, Any]]:
        """Kiểm tra đăng nhập theo username hoặc email"""
        ident = username_or_email.strip().lower()
        if not ident or not password:
            return False, "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.", {}

        row = None
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                    SELECT * FROM accounts WHERE (LOWER(username) = %s OR LOWER(email) = %s) AND is_active = 1 LIMIT 1;
                """, (ident, ident))
                row = cursor.fetchone()
                cursor.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL authenticate_account: {me}")

        if row is None:
            sconn = self._get_sqlite_conn()
            srow = sconn.execute("""
                SELECT * FROM accounts WHERE (LOWER(username) = ? OR LOWER(email) = ?) AND is_active = 1 LIMIT 1;
            """, (ident, ident)).fetchone()
            row = dict(srow) if srow else None
            sconn.close()

        if not row:
            return False, "Tài khoản không tồn tại hoặc đã bị khóa!", {}

        if not check_password_hash(row["password_hash"], password):
            return False, "Mật khẩu không chính xác!", {}

        acc = self._sanitize_account(row)
        logger.info(f"[Auth Login] '{acc['username']}' đăng nhập thành công (role={acc['role']}).")
        return True, "Đăng nhập thành công!", acc

    def create_password_reset_code(self, username_or_email: str) -> Tuple[bool, str, Dict[str, Any]]:
        """Tạo mã OTP 6 số khôi phục mật khẩu lưu vào bảng accounts"""
        ident = username_or_email.strip().lower()
        if not ident:
            return False, "Vui lòng nhập tên đăng nhập hoặc email!", {}

        otp = f"{random.randint(100000, 999999)}"
        expires_str = (datetime.now() + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
        acc_info = None

        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT id, username, full_name, email FROM accounts WHERE LOWER(username) = %s OR LOWER(email) = %s LIMIT 1;", (ident, ident))
                acc_info = cursor.fetchone()
                if acc_info:
                    cursor.execute("UPDATE accounts SET reset_code = %s, reset_expires_at = %s WHERE id = %s;", (otp, expires_str, acc_info["id"]))
                    conn.commit()
                cursor.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL create_password_reset_code: {me}")

        # Cập nhật/fallback SQLite
        sconn = self._get_sqlite_conn()
        if not acc_info:
            srow = sconn.execute("SELECT id, username, full_name, email FROM accounts WHERE LOWER(username) = ? OR LOWER(email) = ? LIMIT 1;", (ident, ident)).fetchone()
            acc_info = dict(srow) if srow else None
        if acc_info:
            sconn.execute("UPDATE accounts SET reset_code = ?, reset_expires_at = ? WHERE LOWER(username) = ?;", (otp, expires_str, acc_info["username"].lower()))
            sconn.commit()
        sconn.close()

        if not acc_info:
            return False, "Không tìm thấy tài khoản hoặc email tương ứng!", {}

        target_email = str(acc_info.get("email") or "").strip()
        if not target_email or "@" not in target_email:
            return False, f"Tài khoản '{acc_info['username']}' chưa liên kết Gmail/Email nên không thể nhận mã OTP!", {}

        logger.info(f"[Forgot Password] Đã tạo mã OTP cho '{acc_info['username']}' (gửi tới {target_email}).")
        return True, f"Đã tạo mã OTP khôi phục mật khẩu cho tài khoản '{acc_info['username']}'.", {
            "username": acc_info["username"],
            "email": target_email,
            "otp": otp
        }

    def reset_password_with_code(self, username_or_email: str, reset_code: str, new_password: str) -> Tuple[bool, str]:
        """Xác thực mã OTP và đổi mật khẩu mới trong bảng accounts"""
        ident = username_or_email.strip().lower()
        code = reset_code.strip()
        if not ident or not code or len(new_password) < 4:
            return False, "Vui lòng nhập đầy đủ thông tin và mật khẩu mới tối thiểu 4 ký tự."

        row = None
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT * FROM accounts WHERE LOWER(username) = %s OR LOWER(email) = %s LIMIT 1;", (ident, ident))
                row = cursor.fetchone()
                if row:
                    if str(row.get("reset_code") or "") != code:
                        cursor.close()
                        conn.close()
                        return False, "Mã OTP khôi phục không đúng!"
                    exp = row.get("reset_expires_at")
                    if exp and isinstance(exp, datetime) and exp < datetime.now():
                        cursor.close()
                        conn.close()
                        return False, "Mã OTP đã hết hạn! Vui lòng lấy mã mới."
                    pw_hash = generate_password_hash(new_password)
                    cursor.execute("UPDATE accounts SET password_hash = %s, reset_code = NULL, reset_expires_at = NULL WHERE id = %s;", (pw_hash, row["id"]))
                    conn.commit()
                    cursor.close()
                    conn.close()
                    # Đồng bộ SQLite
                    try:
                        sconn = self._get_sqlite_conn()
                        sconn.execute("UPDATE accounts SET password_hash = ?, reset_code = NULL, reset_expires_at = NULL WHERE LOWER(username) = ?;", (pw_hash, row["username"].lower()))
                        sconn.commit()
                        sconn.close()
                    except Exception:
                        pass
                    logger.info(f"[Reset Password MySQL] Đã đặt lại mật khẩu thành công cho '{row['username']}'.")
                    return True, "Đặt lại mật khẩu thành công! Bạn có thể đăng nhập ngay bây giờ."
                cursor.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL reset_password_with_code: {me}")

        # Fallback SQLite
        sconn = self._get_sqlite_conn()
        srow = sconn.execute("SELECT * FROM accounts WHERE LOWER(username) = ? OR LOWER(email) = ? LIMIT 1;", (ident, ident)).fetchone()
        if not srow:
            sconn.close()
            return False, "Không tìm thấy tài khoản!"
        row = dict(srow)
        if str(row.get("reset_code") or "") != code:
            sconn.close()
            return False, "Mã OTP khôi phục không đúng!"
        exp_str = row.get("reset_expires_at")
        if exp_str:
            try:
                if datetime.strptime(str(exp_str), "%Y-%m-%d %H:%M:%S") < datetime.now():
                    sconn.close()
                    return False, "Mã OTP đã hết hạn! Vui lòng lấy mã mới."
            except ValueError:
                pass
        pw_hash = generate_password_hash(new_password)
        sconn.execute("UPDATE accounts SET password_hash = ?, reset_code = NULL, reset_expires_at = NULL WHERE id = ?;", (pw_hash, row["id"]))
        sconn.commit()
        sconn.close()
        logger.info(f"[Reset Password SQLite] Đã đặt lại mật khẩu thành công cho '{row['username']}'.")
        return True, "Đặt lại mật khẩu thành công! Bạn có thể đăng nhập ngay bây giờ."

db_manager = DatabaseManager()
