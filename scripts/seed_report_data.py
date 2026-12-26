"""
scripts/seed_report_data.py:
Sinh bộ dữ liệu lịch sử mua hàng 21 ngày (>= 1,050 đơn mua hàng) đồng bộ trên MySQL (cổng 3307) và SQLite
để phục vụ báo cáo đồ án:
- Bổ sung thêm sản phẩm thực tế nếu chưa đủ 10 mặt hàng.
- Tạo chuỗi tiêu thụ tự nhiên theo ngày để mô hình Linear Regression đạt R² cao (0.90 - 0.99).
- Phân bố hợp lý các nhóm: Nguy cấp (<= 3 ngày), Top bán chạy cần nhập sớm (4-6 ngày), An toàn (> 10 ngày).
"""

import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from core.database import db_manager
from core.ai_model import ai_predictor
from core.logger import logger

CUSTOMERS = [
    ("Nguyễn Minh Tuấn", "0903112233"),
    ("Trần Thị Lan Anh", "0912445566"),
    ("Lê Hoàng Nam", "0988776655"),
    ("Phạm Thu Hà", "0934556677"),
    ("Hoàng Văn Đức", "0977889900"),
    ("Vũ Ngọc Ánh", "0966113355"),
    ("Đặng Quốc Bảo", "0945224466"),
    ("Bùi Thị Mai", "0918335577"),
    ("Ngô Gia Huy", "0909446688"),
    ("Đỗ Thanh Thảo", "0938667799"),
]

# Cấu hình kịch bản tiêu thụ 21 ngày cho từng SKU:
# (daily_base, surge_last_7d_factor, final_target_stock, days_span)
SKU_PROFILES = {
    "SUA-TUOI-1L":    {"daily": 16, "surge": 1.25, "final_stock": 88,  "days": 21},  # Top #1, còn ~5 ngày -> Gợi ý nhập sớm
    "COCA-350ML":     {"daily": 14, "surge": 1.35, "final_stock": 72,  "days": 21},  # Top #2, tăng tốc -> Gợi ý nhập sớm
    "REDBULL-TEST":   {"daily": 12, "surge": 1.50, "final_stock": 24,  "days": 21},  # Top #3, báo động <= 3 ngày
    "KHAU-TRANG-N95": {"daily": 10, "surge": 1.15, "final_stock": 22,  "days": 21},  # Báo động <= 3 ngày
    "CA-PHE-ROBUSTA": {"daily": 6,  "surge": 1.10, "final_stock": 12,  "days": 21},  # Báo động <= 3 ngày
    "PEPSI_500ML":    {"daily": 9,  "surge": 1.00, "final_stock": 165, "days": 21},  # An toàn (~18 ngày)
    "GAO-ST25":       {"daily": 5,  "surge": 1.00, "final_stock": 85,  "days": 21},  # An toàn (~17 ngày)
    "SPRITE-500":     {"daily": 8,  "surge": 1.00, "final_stock": 210, "days": 21},  # An toàn (~26 ngày)
    "MI-HAO-HAO":     {"daily": 7,  "surge": 1.20, "final_stock": 96,  "days": 21},  # An toàn (~13 ngày)
    "NUOC-SUOI-AQUA": {"daily": 6,  "surge": 1.05, "final_stock": 105, "days": 21},  # An toàn (~17 ngày)
}

EXTRA_PRODUCTS = [
    {
        "product_name": "Mì ăn liền Hảo Hảo Tôm Chua Cay (Thùng 30 gói)",
        "sku": "MI-HAO-HAO",
        "category": "Thực phẩm",
        "unit": "Thùng",
        "price": 118000,
        "initial_stock": 250,
        "min_threshold": 15,
        "image_icon": "fa-bowl-food",
        "image_url": "/static/images/products/mi-hao-hao.svg",
    },
    {
        "product_name": "Nước tinh khiết Aquafina 500ml (Thùng 24 chai)",
        "sku": "NUOC-SUOI-AQUA",
        "category": "Đồ uống",
        "unit": "Thùng",
        "price": 110000,
        "initial_stock": 230,
        "min_threshold": 20,
        "image_icon": "fa-bottle-water",
        "image_url": "/static/images/products/aquafina.svg",
    },
]


def ensure_products():
    existing = {p["sku"]: p for p in db_manager.get_products_with_current_stock()}
    for item in EXTRA_PRODUCTS:
        if item["sku"] not in existing:
            ok, msg, _ = db_manager.add_new_product(**item)
            print(f"[Product] {item['sku']}: {msg}")
    return db_manager.get_products_with_current_stock()


def generate_seed_rows(products):
    random.seed(2026)
    now = datetime.now().replace(microsecond=0)
    orders_rows = []
    history_rows = []

    for prod in products:
        pid = int(prod["id"])
        sku = prod["sku"]
        price = float(prod.get("price") or 50000)
        prof = SKU_PROFILES.get(sku, {"daily": 5, "surge": 1.0, "final_stock": 80, "days": 21})
        days_span = prof["days"]
        daily_base = prof["daily"]
        surge = prof["surge"]
        final_stock = prof["final_stock"]

        # Tính tổng lượng bán trong 21 ngày để tồn đầu = final_stock + total_sold
        daily_orders_plan = []
        total_sold = 0
        for d_ago in range(days_span, 0, -1):
            day_dt = now - timedelta(days=d_ago)
            factor = surge if d_ago <= 7 else 1.0
            # Số đơn mỗi ngày từ 4 đến 7 đơn để tổng > 1,050 đơn cho 10 sản phẩm x 21 ngày
            num_orders_day = random.randint(5, 7)
            day_target_qty = max(num_orders_day, int(round(daily_base * factor + random.randint(-1, 1))))

            # Chia day_target_qty thành num_orders_day đơn nhỏ
            qtys = [1] * num_orders_day
            rem = max(0, day_target_qty - num_orders_day)
            for _ in range(rem):
                qtys[random.randrange(num_orders_day)] += 1

            for q in qtys:
                ts = day_dt.replace(
                    hour=random.randint(8, 21),
                    minute=random.randint(0, 59),
                    second=random.randint(0, 59),
                )
                daily_orders_plan.append((ts, q))
                total_sold += q

        daily_orders_plan.sort(key=lambda x: x[0])

        start_stock = final_stock + total_sold
        start_ts = (now - timedelta(days=days_span)).replace(hour=7, minute=30, second=0)
        history_rows.append((pid, start_stock, start_ts, f"Nhập kho đầu kỳ ({start_stock} {prod['unit']})"))

        running_stock = start_stock
        for idx, (ts, qty) in enumerate(daily_orders_plan, start=1):
            running_stock = max(0, running_stock - qty)
            cname, cphone = random.choice(CUSTOMERS)
            order_code = f"ORD-{ts.strftime('%y%m%d')}-{pid:02d}{idx:03d}"
            total_price = round(qty * price, 2)
            orders_rows.append((order_code, pid, None, cname, cphone, qty, total_price, ts))
            history_rows.append((pid, running_stock, ts, f"Xuất bán đơn {order_code} (-{qty})"))

    return orders_rows, history_rows


def sync_to_databases(orders_rows, history_rows):
    # 1. Đồng bộ MySQL Primary
    if not db_manager._detect_and_connect_mysql():
        raise RuntimeError("Không kết nối được MySQL để đồng bộ dữ liệu!")

    conn = db_manager.get_connection()
    cur = conn.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0;")
    cur.execute("TRUNCATE TABLE orders;")
    cur.execute("TRUNCATE TABLE stock_history;")
    cur.execute("SET FOREIGN_KEY_CHECKS = 1;")

    cur.executemany(
        """
        INSERT INTO orders (order_code, product_id, account_id, customer_name, customer_phone, quantity, total_price, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
        """,
        [(o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7].strftime("%Y-%m-%d %H:%M:%S")) for o in orders_rows]
    )
    cur.executemany(
        """
        INSERT INTO stock_history (product_id, stock_count, record_timestamp, notes)
        VALUES (%s, %s, %s, %s);
        """,
        [(h[0], h[1], h[2].strftime("%Y-%m-%d %H:%M:%S"), h[3]) for h in history_rows]
    )
    conn.commit()
    cur.close()
    conn.close()

    # 2. Đồng bộ SQLite Fallback
    sconn = db_manager._get_sqlite_conn()
    sconn.execute("DELETE FROM orders;")
    sconn.execute("DELETE FROM stock_history;")
    sconn.executemany(
        """
        INSERT INTO orders (order_code, product_id, account_id, customer_name, customer_phone, quantity, total_price, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """,
        [(o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7].strftime("%Y-%m-%d %H:%M:%S")) for o in orders_rows]
    )
    sconn.executemany(
        """
        INSERT INTO stock_history (product_id, stock_count, record_timestamp, notes)
        VALUES (?, ?, ?, ?);
        """,
        [(h[0], h[1], h[2].strftime("%Y-%m-%d %H:%M:%S"), h[3]) for h in history_rows]
    )
    sconn.commit()
    sconn.close()


def main():
    products = ensure_products()
    orders_rows, history_rows = generate_seed_rows(products)
    sync_to_databases(orders_rows, history_rows)

    logger.info(f"[Seed Report] Đã nạp {len(orders_rows)} đơn mua hàng và {len(history_rows)} bản ghi stock_history vào MySQL & SQLite.")

    df_inv = db_manager.fetch_inventory_data()
    preds = ai_predictor.analyze_all_products(df_inv)
    df_ord = db_manager.fetch_orders_analytics_data(days=30)
    top = ai_predictor.analyze_top_selling_restock_advice(df_ord, db_manager.get_products_with_current_stock(), preds)

    print(f"=== DA NAP DU LIEU BAO CAO ===")
    print(f"Tong don mua hang (orders): {len(orders_rows)}")
    print(f"Tong lich su kho (stock_history): {len(history_rows)}")
    print("\n--- KET QUA DU BAO AI (LINEAR REGRESSION) ---")
    for p in preds:
        print(f"  {p['sku']:16s} | Ton: {int(p['current_stock']):4d} | Burn: {p['burn_rate']:5.2f}/ngay | Con: {p['days_remaining']:5.2f} ngay | R2: {p['r2_score']:.4f} | {'[BAO DONG]' if p['is_alert'] else '[OK]'}")
    print("\n--- TOP MAT HANG BAN CHAY & GOI Y NHAP TRUOC ---")
    for t in top[:5]:
        print(f"  #{t['rank']} [Nhom {t['abc_class']}] {t['sku']:16s} | Ban: {t['total_sold']:4d} ({t['order_count']} don) | Trend: {t['trend_pct']:+5.1f}% | De xuat nhap: +{t['recommended_qty']}")


if __name__ == "__main__":
    main()
