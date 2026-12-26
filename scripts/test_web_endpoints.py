"""
scripts/test_web_endpoints.py: Kiểm thử toàn diện 2 trang Web Client và Server Admin
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from web_app import app

def test_web_routes():
    client = app.test_client()

    print("[1] Test Web Client UI (GET /) & Login UI (GET /login)...")
    res = client.get("/")
    assert res.status_code == 200, f"Lỗi GET /: {res.status_code}"
    assert "SmartStore" in res.data.decode("utf-8")
    res_login_ui = client.get("/login")
    assert res_login_ui.status_code == 200
    print("    -> Thành công! Giao diện Web Client & Trang Đăng nhập tải tốt.")

    print("[1b] Test Phân Quyền (Chưa đăng nhập bị chặn mua & chặn Admin)...")
    res_unauth_order = client.post("/api/order", json={"product_id": 1, "quantity": 1})
    assert res_unauth_order.status_code == 401, f"Expected 401, got {res_unauth_order.status_code}"
    res_unauth_admin = client.get("/admin")
    assert res_unauth_admin.status_code == 302, f"Expected 302 redirect, got {res_unauth_admin.status_code}"

    # Test Gửi OTP Gmail + Đăng ký tài khoản mới + Quên mật khẩu + Đặt lại mật khẩu + Phân quyền customer
    import uuid
    from unittest.mock import patch

    test_user = f"khach_{uuid.uuid4().hex[:6]}"
    test_email = f"{test_user}@gmail.com"
    captured_otp = {}

    def fake_send_otp_email(to_email, username, otp_code, purpose="reset", expires_minutes=15):
        captured_otp["to_email"] = to_email
        captured_otp["username"] = username
        captured_otp["otp_code"] = otp_code
        captured_otp["purpose"] = purpose
        return True, f"Mocked Gmail sent to {to_email}"

    with patch("web_app.send_otp_email", side_effect=fake_send_otp_email):
        res_reg_otp = client.post("/api/auth/register/send-otp", json={
            "username": test_user,
            "email": test_email
        })
    assert res_reg_otp.status_code == 200, f"Lỗi gửi OTP đăng ký: {res_reg_otp.data}"
    assert "otp_demo" not in res_reg_otp.get_json().get("data", {})
    assert captured_otp["to_email"] == test_email
    assert captured_otp["purpose"] == "register"
    reg_otp_code = captured_otp["otp_code"]

    res_reg_bad = client.post("/api/auth/register", json={
        "username": test_user,
        "full_name": "Khách Test Tự Động",
        "email": test_email,
        "phone": "0912345678",
        "otp_code": "000000",
        "password": "pass123",
        "confirm_password": "pass123"
    })
    assert res_reg_bad.status_code == 400, "Sai OTP vẫn cho đăng ký!"

    res_reg = client.post("/api/auth/register", json={
        "username": test_user,
        "full_name": "Khách Test Tự Động",
        "email": test_email,
        "phone": "0912345678",
        "otp_code": reg_otp_code,
        "password": "pass123",
        "confirm_password": "pass123"
    })
    assert res_reg.status_code == 200, f"Lỗi đăng ký: {res_reg.data}"
    assert res_reg.get_json()["user"]["role"] == "customer"

    # Customer không được phép vào /admin (403) hoặc gọi API Admin (403 Forbidden)
    res_forbidden_ui = client.get("/admin")
    assert res_forbidden_ui.status_code == 403, f"Expected 403 on GET /admin for customer, got {res_forbidden_ui.status_code}"
    res_forbidden = client.get("/api/admin/orders")
    assert res_forbidden.status_code == 403, f"Expected 403 for customer, got {res_forbidden.status_code}"
    res_forbidden_admin_login = client.post("/api/auth/login", json={"username": test_user, "password": "pass123", "scope": "admin"})
    assert res_forbidden_admin_login.status_code == 403, f"Expected 403 for customer login to admin scope, got {res_forbidden_admin_login.status_code}"

    # Test Quên mật khẩu & Đặt lại mật khẩu (mock hàm gửi Gmail SMTP để kiểm tra OTP thật không lộ qua API)
    captured_otp.clear()
    with patch("web_app.send_otp_email", side_effect=fake_send_otp_email):
        res_otp = client.post("/api/auth/forgot-password", json={"username_or_email": test_user})
    assert res_otp.status_code == 200, f"Lỗi forgot-password: {res_otp.data}"
    otp_json = res_otp.get_json()
    assert "otp_demo" not in otp_json.get("data", {}), "API không được trả lộ OTP!"
    assert "masked_email" in otp_json.get("data", {})
    assert captured_otp["to_email"] == test_email
    assert captured_otp["purpose"] == "reset"
    otp_code = captured_otp["otp_code"]
    assert len(otp_code) == 6 and otp_code.isdigit()

    res_reset = client.post("/api/auth/reset-password", json={
        "username_or_email": test_user,
        "reset_code": otp_code,
        "new_password": "newpass456"
    })
    assert res_reset.status_code == 200
    client.post("/api/auth/logout", json={"scope": "client"})
    res_login_newpw = client.post("/api/auth/login", json={"username": test_user, "password": "newpass456", "scope": "client"})
    assert res_login_newpw.status_code == 200

    # Đăng nhập bằng tài khoản Admin mẫu và kiểm tra phiên Khách hàng KHÔNG bị ghi đè thành Admin
    res_admin_login = client.post("/api/auth/login", json={"username": "admin", "password": "admin123", "scope": "admin"})
    assert res_admin_login.status_code == 200, f"Lỗi đăng nhập Admin: {res_admin_login.data}"
    assert res_admin_login.get_json()["user"]["role"] == "admin"

    me_client = client.get("/api/auth/me?scope=client").get_json()
    me_admin = client.get("/api/auth/me?scope=admin").get_json()
    assert me_client["authenticated"] and me_client["user"]["username"] == test_user and me_client["user"]["role"] == "customer", f"Client session bị ghi đè: {me_client}"
    assert me_admin["authenticated"] and me_admin["user"]["role"] == "admin", f"Admin session lỗi: {me_admin}"
    print("    -> Thành công! Đăng ký, Đăng nhập, Cô lập phiên Client/Admin & Chặn Khách vào Admin hoạt động chuẩn xác.")

    print("[2] Test Web Server Admin UI (GET /admin)...")
    res = client.get("/admin")
    assert res.status_code == 200, f"Lỗi GET /admin: {res.status_code}"
    admin_html = res.data.decode("utf-8")
    assert "SmartStore Admin" in admin_html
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

    # Test Checkout Giỏ Hàng nhiều sản phẩm + Địa chỉ giao hàng + MB Bank + Webhook tự động xác nhận đúng số tiền
    res_chk = client.post("/api/orders/checkout", json={
        "items": [{"product_id": order_target["id"], "quantity": 1}],
        "customer_name": "Nguyễn Văn Test Giỏ Hàng",
        "customer_phone": "0988112233",
        "shipping_address": "123 Nguyễn Huệ, Quận 1, TP.HCM",
        "payment_method": "MB_BANK"
    })
    assert res_chk.status_code == 200, f"Lỗi checkout giỏ hàng: {res_chk.data}"
    chk_json = res_chk.get_json()
    assert chk_json["data"]["payment_method"] == "MB_BANK"
    pay_code = chk_json["data"]["payment_code"]
    expected_amt = chk_json["data"]["total_amount"]
    assert client.get(f"/api/payments/status/{pay_code}").get_json()["data"]["status"] == "PENDING"

    # Chuyển thiếu tiền -> phải báo UNDERPAID, không xác nhận PAID
    res_under = client.post("/api/webhook/bank-transfer", json={
        "transferType": "in",
        "transferAmount": max(1000, expected_amt - 5000),
        "content": f"MBVCB {pay_code}",
        "referenceCode": "FT_UNDER_1"
    })
    assert res_under.status_code == 200
    assert client.get(f"/api/payments/status/{pay_code}").get_json()["data"]["status"] == "UNDERPAID"

    # Chuyển đủ số tiền -> tự động xác nhận PAID
    with patch("web_app.telegram_client.send_message_with_markup", return_value=(True, "MOCK_BANK_TG")):
        res_paid = client.post("/api/webhook/bank-transfer", json={
            "transferType": "in",
            "transferAmount": expected_amt,
            "content": f"NGUYEN VAN A CHUYEN KHOAN {pay_code}",
            "referenceCode": "FT_PAID_1"
        })
    assert res_paid.status_code == 200
    assert client.get(f"/api/payments/status/{pay_code}").get_json()["data"]["status"] == "PAID"
    print(f"    -> Thành công! Checkout MB Bank ({pay_code}) tự động đối soát thiếu tiền -> đủ tiền (PAID).")

    print("[6] Test API Admin Orders (GET /api/admin/orders) & Top Sellers AI (GET /api/admin/top-sellers)...")
    res = client.get("/api/admin/orders")
    assert res.status_code == 200
    orders_res = res.get_json()
    assert len(orders_res["data"]) > 0
    print(f"    -> Thành công! Server nhận và lưu vết được {len(orders_res['data'])} đơn hàng.")

    res_top = client.get("/api/admin/top-sellers")
    assert res_top.status_code == 200, f"Lỗi GET /api/admin/top-sellers: {res_top.data}"
    top_data = res_top.get_json()["data"]
    assert isinstance(top_data, list) and len(top_data) > 0
    assert "abc_class" in top_data[0] and "recommended_qty" in top_data[0]
    with patch("web_app.telegram_client.send_top_seller_restock_digest", return_value=(True, 200, "MOCK_TOP_1")):
        res_top_tg = client.post("/api/ai/send-top-sellers-telegram")
    assert res_top_tg.status_code == 200, f"Lỗi POST /api/ai/send-top-sellers-telegram: {res_top_tg.data}"
    print(f"    -> Thành công! Top Sellers AI phân tích {len(top_data)} mặt hàng (Top #1: {top_data[0]['product_name']}).")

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
