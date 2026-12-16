"""
core/database.py: Module quản lý kết nối và truy vấn Cơ sở dữ liệu MySQL chính (Primary)
Hỗ trợ Laragon / XAMPP (Port 3307 / 3306)
Đồng thời có cơ chế tự động Fallback sang SQLite nếu dịch vụ MySQL chưa bật.
"""

import os
import uuid
import sqlite3
import socket
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Dict, Any
import pandas as pd
import mysql.connector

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
        conn = sqlite3.connect(str(SQLITE_DB_PATH))
        conn.row_factory = sqlite3.Row
        if not self._sqlite_initialized:
            self._ensure_sqlite_schema(conn)
            self._sqlite_initialized = True
        return conn

    def _ensure_sqlite_schema(self, conn: sqlite3.Connection):
        """Đảm bảo các bảng tối thiểu tồn tại trên SQLite dự phòng"""
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                product_name TEXT NOT NULL,
                category TEXT DEFAULT 'Khác',
                unit TEXT DEFAULT 'Cái',
                price REAL DEFAULT 50000,
                image_icon TEXT DEFAULT 'fa-box',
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
                customer_name TEXT NOT NULL,
                customer_phone TEXT,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                total_price REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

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
                        min_threshold: int = 10, image_icon: str = 'fa-box') -> Tuple[bool, str, Dict[str, Any]]:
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
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # 1. Ghi vào MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO products (sku, product_name, category, unit, price, image_icon, min_threshold)
                    VALUES (%s, %s, %s, %s, %s, %s, %s);
                """, (sku, product_name, category, unit, price, image_icon, min_threshold))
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
                        INSERT OR REPLACE INTO products (id, sku, product_name, category, unit, price, image_icon, min_threshold)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """, (new_id, sku, product_name, category, unit, price, image_icon, min_threshold))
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
                    "image_icon": image_icon
                }
                logger.info(f"[MySQL Thêm Sản Phẩm] Thành công ID #{new_id}: {product_name} ({sku}) | Tồn: {initial_stock} {unit}")
                return True, "Thêm mặt hàng mới vào MySQL thành công!", new_prod

            except mysql.connector.Error as err:
                logger.error(f"Lỗi MySQL khi thêm sản phẩm: {err}")
                if "Duplicate entry" in str(err) or err.errno == 1062:
                    return False, f"Mã SKU '{sku}' đã tồn tại trong MySQL! Vui lòng chọn mã khác.", {}
                return False, f"Lỗi MySQL: {err.msg}", {}

        # 2. Fallback SQLite nếu MySQL offline
        try:
            sconn = self._get_sqlite_conn()
            scur = sconn.cursor()
            scur.execute("""
                INSERT INTO products (sku, product_name, category, unit, price, image_icon, min_threshold)
                VALUES (?, ?, ?, ?, ?, ?, ?);
            """, (sku, product_name, category, unit, price, image_icon, min_threshold))
            new_id = scur.lastrowid
            scur.execute("""
                INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                VALUES (?, ?, ?, ?);
            """, (new_id, now_str, initial_stock, "Khởi tạo mặt hàng mới"))
            sconn.commit()
            sconn.close()
            return True, "Thêm sản phẩm thành công (SQLite)!", {"id": new_id, "sku": sku, "product_name": product_name}
        except Exception as se:
            return False, f"Lỗi: {se}", {}

    def create_customer_order(self, product_id: int, customer_name: str, 
                              customer_phone: str, quantity: int) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Khách đặt mua trên Web Client -> Ghi đơn vào bảng orders và trừ tồn trong stock_history của MySQL
        """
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
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        note = f"Đơn mua #{order_code}: {customer_name} mua {quantity} {product['unit']}"

        # 1. Ghi vào MySQL
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                # Ghi bảng orders
                cursor.execute("""
                    INSERT INTO orders (order_code, customer_name, customer_phone, product_id, quantity, total_price, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s);
                """, (order_code, customer_name, customer_phone, product_id, quantity, total_price, now_str))
                
                # Ghi bảng stock_history (trừ tồn)
                cursor.execute("""
                    INSERT INTO stock_history (product_id, record_timestamp, stock_count, notes)
                    VALUES (%s, %s, %s, %s);
                """, (product_id, now_str, new_stock, note))
                conn.commit()
                cursor.close()
                conn.close()

                # Đồng bộ SQLite dự phòng
                try:
                    sconn = self._get_sqlite_conn()
                    scur = sconn.cursor()
                    scur.execute("""
                        INSERT INTO orders (order_code, customer_name, customer_phone, product_id, quantity, total_price, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?);
                    """, (order_code, customer_name, customer_phone, product_id, quantity, total_price, now_str))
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
                    "customer_name": customer_name,
                    "customer_phone": customer_phone,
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
            INSERT INTO orders (order_code, customer_name, customer_phone, product_id, quantity, total_price, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, (order_code, customer_name, customer_phone, product_id, quantity, total_price, now_str))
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

    def get_recent_orders(self, limit: int = 25) -> List[Dict[str, Any]]:
        """Lấy danh sách các đơn hàng gần nhất từ bảng orders trong MySQL"""
        query = """
            SELECT 
                o.id,
                o.order_code,
                o.customer_name,
                o.customer_phone,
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

    def acknowledge_alert(self, message_id: str, acknowledged_by: str = "Admin") -> bool:
        """Cập nhật trạng thái đã xem cảnh báo khi bấm nút Telegram"""
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        if self._detect_and_connect_mysql():
            try:
                conn = self.get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE alert_logs 
                    SET status = 'ACKNOWLEDGED', acknowledged_by = %s, acknowledged_at = %s
                    WHERE telegram_message_id = %s;
                """, (acknowledged_by, now_str, message_id))
                conn.commit()
                cursor.close()
                conn.close()
            except Exception as me:
                logger.error(f"Lỗi MySQL acknowledge_alert: {me}")

        sconn = self._get_sqlite_conn()
        scur = sconn.cursor()
        scur.execute("""
            UPDATE alert_logs 
            SET status = 'ACKNOWLEDGED', acknowledged_by = ?, acknowledged_at = ?
            WHERE telegram_message_id = ?;
        """, (acknowledged_by, now_str, message_id))
        sconn.commit()
        sconn.close()
        return True

db_manager = DatabaseManager()
