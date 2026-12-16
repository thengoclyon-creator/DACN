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
    admin_html = res.data.decode("utf-8")
    assert "SERVER AI DASHBOARD" in admin_html
    assert "restockModal" in admin_html
    assert "outOfStockBanner" in admin_html
    print("    -> Thành công! Giao diện Web Server Admin (kèm chức năng bổ sung hàng) tải tốt.")

    print("[2b] Test API Trạng Thái CSDL (GET /api/db/status)...")
    res = client.get("/api/db/status")
    assert res.status_code == 200
    db_status = res.get_json()
    assert db_status["status"] == "success"
    print(f"    -> Backend: {db_status['data']['backend']} | {db_status['data']['message']}")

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
    prod_list = client.get("/api/products").get_json()["data"]
    order_target = next(
        (p for p in prod_list if p["sku"] == "REDBULL-TEST" and int(p["current_stock"]) >= 3),
        next((p for p in prod_list if int(p["current_stock"]) >= 3), prod_list[0])
    )
    payload = {
        "product_id": order_target["id"],
        "customer_name": "Nguyễn Văn Client Test",
        "customer_phone": "0988112233",
        "quantity": 3
    }
    res = client.post("/api/order", json=payload)
    assert res.status_code == 200, f"Lỗi order: {res.data}"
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

    print("[7] Test API Bổ Sung Sản Phẩm Hết Hàng (POST /api/inventory/restock)...")
    prod_list = client.get("/api/products").get_json()["data"]
    target_prod = next((p for p in prod_list if p["sku"] == "REDBULL-TEST"), prod_list[-1])
    target_id = target_prod["id"]
    original_stock = int(target_prod["current_stock"])

    # Đưa tồn kho về 0 (mô phỏng hết hàng)
    res_zero = client.post("/api/inventory/update", json={
        "product_id": target_id,
        "new_stock": 0,
        "notes": "Test đưa tồn kho về 0"
    })
    assert res_zero.status_code == 200

    # Kiểm tra validate số lượng bổ sung <= 0
    res_invalid = client.post("/api/inventory/restock", json={
        "product_id": target_id,
        "quantity": 0
    })
    assert res_invalid.status_code == 400

    # Bổ sung 25 đơn vị cho mặt hàng hết hàng
    res_restock = client.post("/api/inventory/restock", json={
        "product_id": target_id,
        "quantity": 25,
        "notes": "Test bổ sung hàng hết"
    })
    assert res_restock.status_code == 200, f"Lỗi restock: {res_restock.data}"
    restock_json = res_restock.get_json()
    assert restock_json["status"] == "success"
    assert restock_json["restock"]["old_stock"] == 0
    assert restock_json["restock"]["added_quantity"] == 25
    assert restock_json["restock"]["new_stock"] == 25
    # Xác nhận GET /api/products và GET /api/admin/predictions phản ánh đúng tồn kho mới
    updated_list = client.get("/api/products").get_json()["data"]
    updated_item = next(p for p in updated_list if p["id"] == target_id)
    assert int(updated_item["current_stock"]) == 25, f"Expected 25, got {updated_item['current_stock']}"
    preds = client.get("/api/admin/predictions").get_json()["data"]
    pred_item = next(p for p in preds if p["product_id"] == target_id)
    assert float(pred_item["current_stock"]) == 25.0
    print(f"    -> Thành công! Bổ sung #{target_id} ({target_prod['sku']}): 0 -> 25 {target_prod['unit']} (Storage: {restock_json['restock']['storage']})")

    # Khôi phục tồn kho ban đầu nếu khác 25
    if original_stock != 25:
        client.post("/api/inventory/update", json={
            "product_id": target_id,
            "new_stock": original_stock,
            "notes": "Khôi phục tồn kho sau test"
        })

    print("\n[+] TOÀN BỘ CÁC CHỨC NĂNG CỦA 2 WEB HOẠT ĐỘNG HOÀN HẢO 100%!")

if __name__ == "__main__":
    test_web_routes()
