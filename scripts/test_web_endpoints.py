"""
scripts/test_web_endpoints.py: Kiểm thử toàn diện 2 trang Web Client và Server Admin
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from web_app import app

def test_web_routes():
    client = app.test_client()

    print("[1] Test Web Client UI (GET /)...")
    res = client.get("/")
    assert res.status_code == 200, f"Lỗi GET /: {res.status_code}"
    assert "SmartStore" in res.data.decode("utf-8")
    print("    -> Thành công! Giao diện Web Client tải tốt.")

    print("[2] Test Web Server Admin UI (GET /admin)...")
    res = client.get("/admin")
    assert res.status_code == 200, f"Lỗi GET /admin: {res.status_code}"
    assert "SERVER AI DASHBOARD" in res.data.decode("utf-8")
    print("    -> Thành công! Giao diện Web Server Admin tải tốt.")

    print("[3] Test API Products (GET /api/products)...")
    res = client.get("/api/products")
    assert res.status_code == 200
    json_data = res.get_json()
    assert json_data["status"] == "success"
    assert len(json_data["data"]) > 0, "Dữ liệu sản phẩm không được rỗng!"
    print(f"    -> Thành công! Lấy được {len(json_data['data'])} sản phẩm.")
    for p in json_data["data"]:
        print(f"       + {p['product_name']} ({p['sku']}): Tồn {p['current_stock']} {p['unit']}, Giá {p['price']} đ")

    print("[4] Test API Admin Thêm Sản Phẩm Mới (POST /api/products/add)...")
    new_prod_payload = {
        "product_name": "Nước Tăng Lực RedBull 250ml",
        "sku": f"REDBULL-TEST",
        "category": "Đồ uống",
        "unit": "Lon",
        "price": 15000,
        "initial_stock": 80,
        "min_threshold": 15,
        "image_icon": "fa-bottle-water"
    }
    res = client.post("/api/products/add", json=new_prod_payload)
    print(f"    -> Thêm sản phẩm response: {res.status_code}")
    # Nếu SKU đã tồn tại từ lần chạy trước thì kiểm tra tiếp
    if res.status_code == 400:
        print("    -> SKU đã tồn tại từ test trước, kiểm tra tiếp bước mua.")
    else:
        assert res.status_code == 200
        print("    -> Thành công! Đã thêm mặt hàng mới vào kho.")

    print("[5] Test API Order Mua Hàng (POST /api/order)...")
    payload = {
        "product_id": 1,
        "customer_name": "Nguyễn Văn Client Test",
        "customer_phone": "0988112233",
        "quantity": 3
    }
    res = client.post("/api/order", json=payload)
    assert res.status_code == 200
    order_res = res.get_json()
    assert order_res["status"] == "success"
    print(f"    -> Thành công! Đã tạo đơn mua hàng: {order_res['order']['order_code']}")
    print(f"    -> Tồn kho mới: {order_res['order']['new_stock']} (cũ: {order_res['order']['old_stock']})")

    print("[6] Test API Admin Orders (GET /api/admin/orders)...")
    res = client.get("/api/admin/orders")
    assert res.status_code == 200
    orders_res = res.get_json()
    assert len(orders_res["data"]) > 0
    print(f"    -> Thành công! Server nhận và lưu vết được {len(orders_res['data'])} đơn hàng.")

    print("\n[+] TOÀN BỘ CÁC CHỨC NĂNG CỦA 2 WEB HOẠT ĐỘNG HOÀN HẢO 100%!")

if __name__ == "__main__":
    test_web_routes()
