"""
scripts/verify_fixes.py: Kiểm tra kết nối MySQL trực tiếp và thuật toán AI sửa lỗi dự đoán Coca
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from core.database import db_manager
from core.ai_model import ai_predictor

def verify():
    print("=== 1. KIỂM TRA KẾT NỐI MYSQL ===")
    status, msg = db_manager.test_connection()
    print(f"Trạng thái: {status} | {msg}")

    print("\n=== 2. DANH SÁCH SẢN PHẨM TRỰC TIẾP TỪ MYSQL ===")
    products = db_manager.get_products_with_current_stock()
    print(f"Tổng số sản phẩm trong MySQL: {len(products)}")
    for p in products:
        print(f"  + ID #{p['id']} [{p['sku']}]: {p['product_name']} | Tồn kho: {p['current_stock']} {p['unit']}")

    print("\n=== 3. KẾT QUẢ DỰ ĐOÁN AI ĐÃ ĐƯỢC CHUẨN HÓA ===")
    df = db_manager.fetch_inventory_data()
    predictions = ai_predictor.analyze_all_products(df)
    for p in predictions:
        alert_tag = "[🚨 BÁO ĐỘNG]" if p['is_alert'] else "[✅ AN TOÀN]"
        print(f"  {alert_tag} {p['product_name']} ({p['sku']}):")
        print(f"     - Tồn kho: {p['current_stock']} {p['unit']}")
        print(f"     - Tốc độ tiêu thụ: {p['burn_rate']} {p['unit']}/ngày")
        print(f"     - Dự báo cạn kiệt: Còn {p['days_remaining']} ngày")
        print(f"     - Ghi chú trạng thái: {p['status_note']}")
        print("     --------------------------------------------------")

if __name__ == "__main__":
    verify()

