"""
web_app.py: Máy chủ Web tích hợp 2 giao diện:
1. Web Client (http://localhost:5000/): Khách hàng xem sản phẩm và đặt mua hàng
2. Web Server Admin (http://localhost:5000/admin): Quản trị viên theo dõi đơn hàng, kiểm kê kho, thêm sản phẩm mới và hệ thống AI tự động cảnh báo qua Telegram
"""

import os
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from datetime import datetime
from config import WEBHOOK_HOST, WEBHOOK_PORT, TELEGRAM_BOT_TOKEN, BANK_WEBHOOK_SECRET
from core.logger import logger
from core.database import db_manager
from core.ai_model import ai_predictor
from core.telegram_client import telegram_client
from core.email_client import send_otp_email, mask_email
from core.pipeline import pipeline

app = Flask(__name__, template_folder="templates")
app.secret_key = os.getenv("FLASK_SECRET_KEY", "smart-inventory-ai-secret-key-2026")
app.config["TEMPLATES_AUTO_RELOAD"] = True

# ====================================================================
# HÀM HỖ TRỢ XÁC THỰC & PHÂN QUYỀN (AUTHENTICATION & RBAC)
# ====================================================================

def get_customer_user():
    u = session.get("customer_user")
    if u and u.get("role") == "customer":
        return u
    return None

def get_admin_user():
    u = session.get("admin_user")
    if u and u.get("role") == "admin":
        return u
    return None

def get_current_user(scope: str = None):
    if scope == "admin":
        return get_admin_user()
    if scope == "client":
        return get_customer_user()
    return get_customer_user() or get_admin_user()

def login_required_api(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not get_customer_user():
            return jsonify({
                "status": "error",
                "code": "AUTH_REQUIRED",
                "message": "Vui lòng đăng nhập tài khoản Khách hàng để đặt mua hàng!"
            }), 401
        return f(*args, **kwargs)
    return decorated

def admin_required_api(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        admin_user = get_admin_user()
        if admin_user:
            return f(*args, **kwargs)
        if get_customer_user():
            return jsonify({
                "status": "error",
                "code": "FORBIDDEN",
                "message": "Tài khoản Khách hàng không có quyền Quản trị (Admin)!"
            }), 403
        return jsonify({
            "status": "error",
            "code": "AUTH_REQUIRED",
            "message": "Vui lòng đăng nhập bằng tài khoản Quản trị viên!"
        }), 401
    return decorated

# ====================================================================
# 1. CÁC ĐƯỜNG DẪN GIAO DIỆN WEB (UI ROUTES)
# ====================================================================

@app.route("/", methods=["GET"])
def client_store():
    """Giao diện Web Client: Khách hàng mua sắm trực tuyến"""
    return render_template("client.html")

@app.route("/client", methods=["GET"])
def client_redirect():
    return redirect(url_for("client_store"))

@app.route("/login", methods=["GET"])
def login_page():
    """Trang Đăng nhập, Đăng ký và Quên mật khẩu"""
    return render_template("login.html")

@app.route("/admin", methods=["GET"])
def admin_dashboard():
    """Giao diện Web Server / Admin: Chỉ cho phép tài khoản có quyền admin truy cập"""
    admin_user = get_admin_user()
    if admin_user:
        return render_template("admin.html", admin_user=admin_user)
    customer_user = get_customer_user()
    if customer_user:
        return render_template("forbidden.html", user=customer_user), 403
    return redirect(url_for("login_page", next="/admin", scope="admin", error="auth_required"))

# ====================================================================
# 1.5 API XÁC THỰC: ĐĂNG KÝ, ĐĂNG NHẬP, ĐĂNG XUẤT, QUÊN MẬT KHẨU
# ====================================================================

@app.route("/api/auth/me", methods=["GET"])
def api_auth_me():
    scope = str(request.args.get("scope") or "client").strip().lower()
    user = get_current_user(scope=scope)
    return jsonify({"status": "success", "authenticated": bool(user), "user": user}), 200

@app.route("/api/auth/register/send-otp", methods=["POST"])
def api_auth_register_send_otp():
    data = request.get_json(force=True, silent=True) or {}
    email = str(data.get("email") or "").strip()
    username = str(data.get("username") or "").strip()

    success, msg, info = db_manager.create_registration_otp(email=email, username=username)
    if not success:
        return jsonify({"status": "error", "message": msg}), 400

    sent_ok, mail_msg = send_otp_email(
        to_email=info["email"],
        username=info["display_name"],
        otp_code=info["otp"],
        purpose="register"
    )
    if not sent_ok:
        return jsonify({"status": "error", "message": mail_msg}), 500

    masked = mask_email(info["email"])
    return jsonify({
        "status": "success",
        "message": f"Đã gửi mã OTP 6 chữ số tới Gmail {masked}. Vui lòng kiểm tra Hộp thư đến (hoặc Spam).",
        "data": {"masked_email": masked}
    }), 200

@app.route("/api/auth/register", methods=["POST"])
def api_auth_register():
    data = request.get_json(force=True, silent=True) or {}
    username = str(data.get("username") or "").strip()
    full_name = str(data.get("full_name") or "").strip()
    email = str(data.get("email") or "").strip()
    phone = str(data.get("phone") or "").strip()
    password = str(data.get("password") or "")
    confirm_password = str(data.get("confirm_password") or password)
    otp_code = str(data.get("otp_code") or "").strip()

    if len(username) < 3:
        return jsonify({"status": "error", "message": "Tên đăng nhập phải có ít nhất 3 ký tự!"}), 400
    if not full_name:
        return jsonify({"status": "error", "message": "Vui lòng nhập họ và tên!"}), 400
    if not email or "@" not in email:
        return jsonify({"status": "error", "message": "Vui lòng nhập địa chỉ Gmail/Email hợp lệ!"}), 400
    if len(password) < 4:
        return jsonify({"status": "error", "message": "Mật khẩu phải có ít nhất 4 ký tự!"}), 400
    if password != confirm_password:
        return jsonify({"status": "error", "message": "Mật khẩu xác nhận không khớp!"}), 400

    otp_ok, otp_msg = db_manager.verify_registration_otp(email=email, otp_code=otp_code)
    if not otp_ok:
        return jsonify({"status": "error", "message": otp_msg}), 400

    success, msg, acc = db_manager.register_account(
        username=username,
        full_name=full_name,
        email=email,
        phone=phone,
        password=password,
        role="customer"
    )
    if not success:
        return jsonify({"status": "error", "message": msg}), 400

    db_manager.consume_registration_otp(email)
    session["customer_user"] = acc
    return jsonify({"status": "success", "message": msg, "user": acc}), 200

@app.route("/api/auth/login", methods=["POST"])
def api_auth_login():
    data = request.get_json(force=True, silent=True) or {}
    username_or_email = str(data.get("username") or data.get("username_or_email") or "").strip()
    password = str(data.get("password") or "")
    scope = str(data.get("scope") or "auto").strip().lower()

    success, msg, acc = db_manager.authenticate_account(username_or_email, password)
    if not success:
        return jsonify({"status": "error", "message": msg}), 401

    role = acc.get("role")
    if scope == "admin":
        if role != "admin":
            return jsonify({
                "status": "error",
                "code": "FORBIDDEN",
                "message": "Tài khoản Khách hàng không có quyền đăng nhập vào trang Quản trị (Admin)!"
            }), 403
        session["admin_user"] = acc
    elif scope == "client":
        if role != "customer":
            return jsonify({
                "status": "error",
                "code": "FORBIDDEN",
                "message": "Đây là tài khoản Quản trị (Admin). Vui lòng dùng tài khoản Khách hàng để mua hàng!"
            }), 403
        session["customer_user"] = acc
    else:
        if role == "admin":
            session["admin_user"] = acc
        else:
            session["customer_user"] = acc

    return jsonify({"status": "success", "message": msg, "user": acc}), 200

@app.route("/api/auth/logout", methods=["POST"])
def api_auth_logout():
    data = request.get_json(force=True, silent=True) or {}
    scope = str(data.get("scope") or "all").strip().lower()
    if scope == "client":
        session.pop("customer_user", None)
    elif scope == "admin":
        session.pop("admin_user", None)
    else:
        session.pop("customer_user", None)
        session.pop("admin_user", None)
        session.pop("user", None)
    return jsonify({"status": "success", "message": "Đã đăng xuất thành công!"}), 200

@app.route("/api/auth/forgot-password", methods=["POST"])
def api_auth_forgot_password():
    data = request.get_json(force=True, silent=True) or {}
    ident = str(data.get("username_or_email") or "").strip()
    success, msg, info = db_manager.create_password_reset_code(ident)
    if not success:
        status_code = 400 if "Gmail" in msg or "Email" in msg else 404
        return jsonify({"status": "error", "message": msg}), status_code

    sent_ok, mail_msg = send_otp_email(
        to_email=info["email"],
        username=info["username"],
        otp_code=info["otp"],
        purpose="reset"
    )
    if not sent_ok:
        return jsonify({"status": "error", "message": mail_msg}), 500

    masked = mask_email(info["email"])
    return jsonify({
        "status": "success",
        "message": f"Đã gửi mã OTP 6 chữ số tới Gmail {masked}. Vui lòng kiểm tra Hộp thư đến (hoặc Spam).",
        "data": {
            "username": info["username"],
            "masked_email": masked
        }
    }), 200

@app.route("/api/auth/reset-password", methods=["POST"])
def api_auth_reset_password():
    data = request.get_json(force=True, silent=True) or {}
    ident = str(data.get("username_or_email") or "").strip()
    reset_code = str(data.get("reset_code") or "").strip()
    new_password = str(data.get("new_password") or "")
    success, msg = db_manager.reset_password_with_code(ident, reset_code, new_password)
    if not success:
        return jsonify({"status": "error", "message": msg}), 400
    return jsonify({"status": "success", "message": msg}), 200

@app.route("/diagram", methods=["GET"])
def show_diagram():
    """Trang sơ đồ nguyên lý hoạt động trực quan kèm nút xuất ảnh PNG"""
    return render_template("diagram.html")

@app.route("/diagram/download-svg", methods=["GET"])
def download_diagram_svg():
    """Tải file SVG trực tiếp từ máy chủ"""
    import os
    from flask import send_file
    svg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mo_hinh_kientruc_do_an.svg")
    return send_file(svg_path, mimetype="image/svg+xml", as_attachment=True, download_name="mo_hinh_kientruc_do_an.svg")

@app.route("/document", methods=["GET"])
@app.route("/docs", methods=["GET"])
def show_document():
    """Trang xem và in tài liệu báo cáo giải thích kiến trúc đồ án"""
    return render_template("document.html")

@app.route("/document/download", methods=["GET"])
def download_document_md():
    """Tải trực tiếp file báo cáo chi tiết Markdown (.md)"""
    import os
    from flask import send_file
    doc_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "BAO_CAO_GIAI_THICH_KIEN_TRUC_DO_AN.md")
    return send_file(doc_path, mimetype="text/markdown; charset=utf-8", as_attachment=True, download_name="BAO_CAO_GIAI_THICH_KIEN_TRUC_DO_AN.md")

# ====================================================================
# 2. CÁC API DÀNH CHO WEB CLIENT (MUA HÀNG)
# ====================================================================

@app.route("/api/products", methods=["GET"])
def api_get_products():
    """Lấy danh mục sản phẩm kèm lượng tồn kho thực tế hiện tại và giá bán"""
    try:
        products = db_manager.get_products_with_current_stock()
        # Chuyển đổi an toàn dữ liệu để serialize JSON
        clean_products = []
        for p in products:
            p_dict = dict(p)
            if isinstance(p_dict.get("last_updated"), datetime):
                p_dict["last_updated"] = p_dict["last_updated"].strftime("%d/%m/%Y %H:%M")
            elif p_dict.get("last_updated") is not None:
                p_dict["last_updated"] = str(p_dict["last_updated"])
            p_dict["price"] = float(p_dict.get("price") or 50000)
            p_dict["current_stock"] = int(p_dict.get("current_stock") or 0)
            p_dict["min_threshold"] = int(p_dict.get("min_threshold") or 10)
            p_dict["image_url"] = str(p_dict.get("image_url") or "").strip() or "/static/images/products/default-product.svg"
            clean_products.append(p_dict)
            
        return jsonify({"status": "success", "data": clean_products}), 200
    except Exception as e:
        logger.error(f"[API Products Error] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/order", methods=["POST"])
@login_required_api
def api_create_order():
    """
    Tiếp nhận đơn mua hàng từ Web Client (yêu cầu đã đăng nhập):
    1. Kiểm tra tồn kho & trừ số lượng trong Database
    2. Ghi nhận đơn hàng vào bảng orders (kèm account_id)
    3. Tự động kích hoạt AI phân tích lại chuỗi tiêu thụ
    4. Nếu chạm ngưỡng nguy hiểm, AI tự động BẮN CẢNH BÁO TELEGRAM NGAY LẬP TỨC!
    """
    user = get_customer_user()
    data = request.get_json(force=True, silent=True) or {}
    product_id = data.get("product_id")
    customer_name = str(data.get("customer_name") or user.get("full_name") or user.get("username") or "Khách hàng").strip()
    customer_phone = str(data.get("customer_phone") or user.get("phone") or "").strip()
    shipping_address = str(data.get("shipping_address") or "").strip()
    payment_method = str(data.get("payment_method") or "COD").strip()
    try:
        quantity = int(data.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1

    if not product_id or quantity <= 0:
        return jsonify({"status": "error", "message": "Thông tin đặt hàng không hợp lệ"}), 400

    logger.info(f"[Web Client] User '{user.get('username')}' mua {quantity} sản phẩm #{product_id}")

    # 1. Trừ tồn kho và ghi đơn
    success, msg, order_data = db_manager.create_customer_order(
        product_id=int(product_id),
        customer_name=customer_name,
        customer_phone=customer_phone,
        quantity=quantity,
        account_id=user.get("id"),
        shipping_address=shipping_address,
        payment_method=payment_method
    )

    if not success:
        return jsonify({"status": "error", "message": msg}), 400

    # 2. Kích hoạt AI phân tích tốc độ tiêu thụ sau khi xuất kho (gửi Telegram chạy nền để Web phản hồi tức thì)
    logger.info(f"[*] Đang kích hoạt mô hình AI đánh giá nguy cơ cạn kiệt cho sản phẩm #{product_id}...")
    ai_check = pipeline.check_single_product_after_activity(int(product_id), async_telegram=True)

    return jsonify({
        "status": "success",
        "message": msg,
        "order": order_data,
        "ai_alert": ai_check
    }), 200

@app.route("/api/orders/checkout", methods=["POST"])
@login_required_api
def api_checkout_cart():
    """Thanh toán giỏ hàng gồm nhiều sản phẩm kèm địa chỉ giao hàng & phương thức thanh toán"""
    user = get_customer_user()
    data = request.get_json(force=True, silent=True) or {}
    items = data.get("items") or []
    customer_name = str(data.get("customer_name") or user.get("full_name") or user.get("username") or "").strip()
    customer_phone = str(data.get("customer_phone") or user.get("phone") or "").strip()
    shipping_address = str(data.get("shipping_address") or "").strip()
    payment_method = str(data.get("payment_method") or "COD").strip().upper()

    if not customer_name or not customer_phone:
        return jsonify({"status": "error", "message": "Vui lòng nhập đầy đủ họ tên và số điện thoại!"}), 400
    if not shipping_address:
        return jsonify({"status": "error", "message": "Vui lòng nhập địa chỉ giao hàng!"}), 400
    if payment_method not in ("COD", "MB_BANK"):
        return jsonify({"status": "error", "message": "Phương thức thanh toán không hợp lệ!"}), 400

    ok, msg, res_data = db_manager.create_cart_checkout(
        items=items,
        customer_name=customer_name,
        customer_phone=customer_phone,
        shipping_address=shipping_address,
        payment_method=payment_method,
        account_id=user.get("id")
    )
    if not ok:
        return jsonify({"status": "error", "message": msg}), 400

    for pid in res_data.get("product_ids", []):
        pipeline.check_single_product_after_activity(int(pid), async_telegram=True)

    return jsonify({
        "status": "success",
        "message": msg,
        "data": res_data
    }), 200

@app.route("/api/payments/status/<string:payment_code>", methods=["GET"])
def api_payment_status(payment_code: str):
    """Kiểm tra trạng thái thanh toán tự động (Client polling mỗi 2.5s khi chờ quét QR)"""
    tx = db_manager.get_payment_status(payment_code)
    if not tx:
        return jsonify({"status": "error", "message": "Không tìm thấy mã thanh toán!"}), 404
    return jsonify({"status": "success", "data": tx}), 200

@app.route("/api/webhook/bank-transfer", methods=["POST"])
def api_bank_transfer_webhook():
    """
    Webhook nhận biến động số dư tự động từ ngân hàng (SePay / Casso / MB Bank):
    - Xác thực secret (nếu BANK_WEBHOOK_SECRET được cấu hình trong .env).
    - Tự động đọc mã thanh toán SM... và kiểm tra đúng số tiền đơn hàng.
    - Cập nhật trạng thái PAID tự động không cần quản lý duyệt tay.
    """
    if BANK_WEBHOOK_SECRET:
        auth_header = request.headers.get("Authorization", "")
        token_header = request.headers.get("secure-token", "") or request.headers.get("X-Webhook-Secret", "")
        valid_auth = (
            auth_header == f"Apikey {BANK_WEBHOOK_SECRET}"
            or auth_header == f"Bearer {BANK_WEBHOOK_SECRET}"
            or token_header == BANK_WEBHOOK_SECRET
        )
        if not valid_auth:
            return jsonify({"status": "error", "message": "Unauthorized webhook secret"}), 401

    payload = request.get_json(force=True, silent=True) or {}
    events = []
    # Chuẩn Casso: {"error": 0, "data": [{"amount": ..., "description": ..., "tid": ...}]}
    if isinstance(payload.get("data"), list):
        for item in payload["data"]:
            events.append({
                "amount": float(item.get("amount") or 0),
                "content": str(item.get("description") or item.get("content") or ""),
                "tx_id": str(item.get("tid") or item.get("id") or ""),
                "is_in": float(item.get("amount") or 0) > 0,
            })
    else:
        # Chuẩn SePay hoặc generic webhook
        transfer_type = str(payload.get("transferType") or "in").lower()
        amt = float(payload.get("transferAmount") or payload.get("amount") or 0)
        events.append({
            "amount": amt,
            "content": str(payload.get("content") or payload.get("description") or ""),
            "tx_id": str(payload.get("referenceCode") or payload.get("id") or payload.get("transaction_id") or ""),
            "is_in": transfer_type == "in" and amt > 0,
        })

    results = []
    for ev in events:
        if not ev["is_in"]:
            continue
        ok, msg, info = db_manager.process_bank_transfer_webhook(
            content=ev["content"],
            received_amount=ev["amount"],
            bank_tx_id=ev["tx_id"]
        )
        results.append({"matched": ok, "message": msg, "data": info})
        if ok and info.get("status") == "PAID":
            try:
                telegram_client.send_message_with_markup(
                    "",
                    (
                        f"💰 <b>[TỰ ĐỘNG XÁC NHẬN CHUYỂN KHOẢN MB BANK]</b>\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\n"
                        f"🧾 <b>Mã thanh toán:</b> <code>{info.get('payment_code')}</code>\n"
                        f"💵 <b>Số tiền đã nhận:</b> <b>{info.get('received_amount'):,.0f} đ</b>\n"
                        f"🏦 <b>Mã GD Ngân hàng:</b> <code>{info.get('bank_tx_id') or 'N/A'}</code>\n"
                        f"✅ <i>Hệ thống đã tự động xác nhận đơn hàng thanh toán đủ!</i>"
                    )
                )
            except Exception as te:
                logger.warning(f"Không gửi được thông báo Telegram sau webhook bank: {te}")

    return jsonify({"status": "success", "processed": len(results), "results": results}), 200

# ====================================================================
# 3. CÁC API DÀNH CHO WEB SERVER / ADMIN (KIỂM KÊ & AI & THÊM SẢN PHẨM)
# ====================================================================

@app.route("/api/products/add", methods=["POST"])
@admin_required_api
def api_add_product():
    """
    Admin Server thêm một mặt hàng hoàn toàn mới vào kho
    """
    data = request.get_json(force=True, silent=True) or {}
    product_name = str(data.get("product_name") or "").strip()
    sku = str(data.get("sku") or "").strip()
    category = str(data.get("category") or "Khác").strip()
    unit = str(data.get("unit") or "Cái").strip()
    try:
        price = float(data.get("price") or 50000)
        initial_stock = int(data.get("initial_stock") or 10)
        min_threshold = int(data.get("min_threshold") or 10)
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Giá hoặc số lượng không hợp lệ"}), 400

    image_icon = str(data.get("image_icon") or "fa-box").strip()
    image_url = str(data.get("image_url") or "").strip()

    if not product_name or not sku:
        return jsonify({"status": "error", "message": "Vui lòng nhập tên sản phẩm và mã SKU"}), 400

    success, msg, new_prod = db_manager.add_new_product(
        product_name=product_name,
        sku=sku,
        category=category,
        unit=unit,
        price=price,
        initial_stock=initial_stock,
        min_threshold=min_threshold,
        image_icon=image_icon,
        image_url=image_url
    )

    if success:
        return jsonify({"status": "success", "message": msg, "product": new_prod}), 200
    else:
        return jsonify({"status": "error", "message": msg}), 400

@app.route("/api/products/<int:product_id>/image", methods=["POST"])
@admin_required_api
def api_update_product_image(product_id: int):
    """Admin cập nhật URL hình ảnh cho sản phẩm đã có"""
    data = request.get_json(force=True, silent=True) or {}
    image_url = str(data.get("image_url") or "").strip()
    if not image_url:
        return jsonify({"status": "error", "message": "Vui lòng nhập đường dẫn URL hình ảnh!"}), 400

    success, msg = db_manager.update_product_image(product_id=product_id, image_url=image_url)
    if success:
        return jsonify({"status": "success", "message": msg, "image_url": image_url}), 200
    return jsonify({"status": "error", "message": msg}), 400

@app.route("/api/admin/predictions", methods=["GET"])
@admin_required_api
def api_admin_predictions():
    """Truy vấn dữ liệu lịch sử và chạy mô hình hồi quy AI tính Burn Rate & số ngày còn lại"""
    try:
        df = db_manager.fetch_inventory_data()
        if df.empty:
            return jsonify({"status": "success", "data": []}), 200

        predictions = ai_predictor.analyze_all_products(df)
        return jsonify({"status": "success", "data": predictions}), 200
    except Exception as e:
        logger.error(f"[API Admin Predictions Error] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

def _build_top_sellers_analysis():
    """Tính toán danh sách mặt hàng bán chạy & đề xuất nhập hàng trước từ đơn hàng + tồn kho"""
    orders_df = db_manager.fetch_orders_analytics_data(days=30)
    products_list = db_manager.get_products_with_current_stock()
    inv_df = db_manager.fetch_inventory_data()
    predictions = ai_predictor.analyze_all_products(inv_df) if not inv_df.empty else []
    return ai_predictor.analyze_top_selling_restock_advice(
        orders_df=orders_df,
        products_list=products_list,
        predictions_list=predictions
    )

@app.route("/api/admin/top-sellers", methods=["GET"])
@admin_required_api
def api_admin_top_sellers():
    """Trả về phân tích AI các mặt hàng bán chạy nhất và gợi ý nhập hàng trước"""
    try:
        data = _build_top_sellers_analysis()
        return jsonify({"status": "success", "data": data}), 200
    except Exception as e:
        logger.error(f"[API Admin Top Sellers Error] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/ai/send-top-sellers-telegram", methods=["POST"])
@admin_required_api
def api_send_top_sellers_telegram():
    """Gửi báo cáo các mặt hàng bán nhiều & đề xuất nhập hàng trước qua Telegram cho Quản lý"""
    try:
        top_items = _build_top_sellers_analysis()
        if not top_items:
            return jsonify({"status": "error", "message": "Chưa có dữ liệu sản phẩm để phân tích!"}), 404
        ok, status_code, msg_id = telegram_client.send_top_seller_restock_digest(top_items)
        if ok:
            early_count = sum(1 for x in top_items if x.get("should_restock_early"))
            return jsonify({
                "status": "success",
                "message": f"Đã gửi báo cáo Top bán chạy & gợi ý nhập trước ({early_count} mặt hàng cần chú ý) qua Telegram!",
                "message_id": msg_id
            }), 200
        return jsonify({"status": "error", "message": f"Lỗi gửi Telegram (HTTP {status_code})"}), 500
    except Exception as e:
        logger.error(f"[API Send Top Sellers Telegram Error] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/admin/orders", methods=["GET"])
@admin_required_api
def api_admin_orders():
    """Lấy danh sách các đơn hàng mới nhất từ Web Client kèm tổng số đơn thực tế"""
    orders = db_manager.get_recent_orders(limit=25)
    for o in orders:
        if o.get("total_price") is not None:
            o["total_price"] = float(o["total_price"])
    total_orders = db_manager.get_total_orders_count()
    return jsonify({"status": "success", "data": orders, "total_orders": total_orders}), 200

@app.route("/api/inventory/update", methods=["POST"])
@admin_required_api
def api_inventory_update():
    """Kiểm kê hoặc nhập thêm hàng thủ công từ Server Admin"""
    data = request.get_json(force=True, silent=True) or {}
    product_id = data.get("product_id")
    new_stock = data.get("new_stock")
    notes = str(data.get("notes") or "Kiểm kê định kỳ").strip()

    if product_id is None or new_stock is None:
        return jsonify({"status": "error", "message": "Vui lòng chọn sản phẩm và nhập số lượng"}), 400

    try:
        product_id = int(product_id)
        new_stock = int(new_stock)
        if new_stock < 0:
            return jsonify({"status": "error", "message": "Số lượng tồn kho không được âm"}), 400
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Dữ liệu nhập không phải là số hợp lệ"}), 400

    success = db_manager.update_inventory_manual(
        product_id=product_id,
        new_stock=new_stock,
        notes=notes
    )

    if success:
        # Kích hoạt lại AI sau kiểm kê (gửi Telegram chạy nền nếu có cảnh báo)
        ai_check = pipeline.check_single_product_after_activity(product_id, async_telegram=True)
        return jsonify({"status": "success", "message": "Cập nhật kiểm kê thành công", "ai_check": ai_check}), 200
    else:
        return jsonify({"status": "error", "message": "Không thể cập nhật kiểm kê"}), 500

@app.route("/api/inventory/restock", methods=["POST"])
@admin_required_api
def api_inventory_restock():
    """Bổ sung thêm số lượng hàng hóa cho sản phẩm (đặc biệt các mặt hàng đã hết hoặc sắp hết)"""
    data = request.get_json(force=True, silent=True) or {}
    product_id = data.get("product_id")
    raw_qty = data.get("quantity") if data.get("quantity") is not None else data.get("add_quantity")
    notes = str(data.get("notes") or "Nhập bổ sung hàng vào kho").strip()

    if product_id is None or raw_qty is None:
        return jsonify({"status": "error", "message": "Vui lòng chọn sản phẩm và nhập số lượng bổ sung"}), 400

    try:
        product_id = int(product_id)
        add_quantity = int(raw_qty)
        if add_quantity <= 0:
            return jsonify({"status": "error", "message": "Số lượng bổ sung phải lớn hơn 0"}), 400
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Dữ liệu số lượng bổ sung không hợp lệ"}), 400

    success, msg, restock_data = db_manager.restock_product(
        product_id=product_id,
        add_quantity=add_quantity,
        notes=notes
    )

    if not success:
        status_code = 404 if "Không tìm thấy" in msg else 400
        return jsonify({"status": "error", "message": msg}), status_code

    ai_check = pipeline.check_single_product_after_activity(product_id, send_alert=False)
    return jsonify({
        "status": "success",
        "message": msg,
        "restock": restock_data,
        "ai_check": ai_check
    }), 200

@app.route("/api/db/status", methods=["GET"])
def api_db_status():
    """Kiểm tra trạng thái kết nối cơ sở dữ liệu (MySQL hoặc SQLite dự phòng)"""
    try:
        status_info = db_manager.get_db_status()
        return jsonify({"status": "success", "data": status_info}), 200
    except Exception as e:
        logger.error(f"[API DB Status Error] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/ai/scan", methods=["POST"])
@admin_required_api
def api_ai_scan():
    """Chạy quét toàn diện AI cho tất cả sản phẩm và bắn cảnh báo sớm qua Telegram"""
    result = pipeline.run()
    return jsonify(result), 200

@app.route("/api/ai/alert-product/<int:product_id>", methods=["POST"])
@admin_required_api
def api_alert_product(product_id: int):
    """Bắn thông báo Telegram cưỡng chế cho một sản phẩm cụ thể"""
    df = db_manager.fetch_inventory_data()
    df_prod = df[df["product_id"] == product_id]
    if df_prod.empty:
        return jsonify({"status": "error", "message": "Không tìm thấy sản phẩm"}), 404

    prediction = ai_predictor.predict_product_stockout(df_prod)
    success, status_code, msg_id = telegram_client.send_stock_alert(prediction)
    if success:
        db_manager.log_alert_sent(
            product_id=product_id,
            burn_rate=prediction["burn_rate"],
            days_remaining=prediction["days_remaining"],
            http_status_code=status_code,
            telegram_message_id=msg_id
        )
        return jsonify({"status": "success", "message": "Đã gửi cảnh báo thành công"}), 200
    else:
        return jsonify({"status": "error", "message": f"Lỗi gửi API (HTTP {status_code})"}), 500

@app.route("/api/admin/alerts", methods=["GET"])
@admin_required_api
def api_admin_alerts():
    """Lấy danh sách nhật ký cảnh báo Telegram và phản hồi xác nhận / tạo phiếu nhập"""
    try:
        alerts = db_manager.get_recent_alerts(limit=25)
        return jsonify({"status": "success", "data": alerts}), 200
    except Exception as e:
        logger.error(f"[API Admin Alerts Error] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/admin/restock-requests", methods=["GET"])
@admin_required_api
def api_admin_restock_requests():
    """Lấy danh sách phiếu nhập hàng gửi từ Telegram chờ Admin xác nhận"""
    try:
        reqs = db_manager.get_restock_requests(limit=30)
        return jsonify({"status": "success", "data": reqs}), 200
    except Exception as e:
        logger.error(f"[API Admin Restock Requests Error] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/admin/restock-requests/<int:req_id>/approve", methods=["POST"])
@admin_required_api
def api_approve_restock_request(req_id: int):
    """Web Admin xác nhận phiếu nhập từ Telegram -> cộng tồn kho thực tế và đồng bộ toàn hệ thống"""
    user = get_admin_user()
    admin_name = (user or {}).get("full_name") or (user or {}).get("username") or "Admin"
    ok, msg, data = db_manager.approve_restock_request(req_id, approved_by=admin_name)
    if not ok:
        return jsonify({"status": "error", "message": msg}), 400

    # Tính lại AI (không bắn cảnh báo mới vì vừa nhập hàng)
    ai_check = pipeline.check_single_product_after_activity(int(data["product_id"]), send_alert=False)

    # Báo ngược lại cho quản lý bên Telegram biết phiếu đã được Web Admin duyệt & đồng bộ
    target_chat = data.get("telegram_chat_id") or ""
    telegram_client.send_message_with_markup(
        target_chat,
        (
            f"✅ <b>[WEB ADMIN ĐÃ XÁC NHẬN &amp; ĐỒNG BỘ KHO]</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🧾 <b>Mã phiếu:</b> <code>{data.get('request_code')}</code>\n"
            f"📦 <b>Sản phẩm:</b> {data.get('product_name')} (<code>{data.get('sku')}</code>)\n"
            f"➕ <b>Số lượng đã nhập:</b> <b>+{data.get('added_quantity')} {data.get('unit')}</b>\n"
            f"📊 <b>Tồn kho hiện tại:</b> <b>{data.get('new_stock')} {data.get('unit')}</b>\n"
            f"👤 <b>Người duyệt:</b> {admin_name}\n"
            f"🔄 <i>Dữ liệu đã đồng bộ lên Web Client &amp; Web Admin!</i>"
        )
    )

    return jsonify({"status": "success", "message": msg, "data": data, "ai_check": ai_check}), 200

@app.route("/api/admin/restock-requests/<int:req_id>/reject", methods=["POST"])
@admin_required_api
def api_reject_restock_request(req_id: int):
    """Web Admin từ chối phiếu nhập từ Telegram"""
    user = get_admin_user()
    admin_name = (user or {}).get("full_name") or (user or {}).get("username") or "Admin"
    ok, msg, data = db_manager.reject_restock_request(req_id, rejected_by=admin_name)
    if not ok:
        return jsonify({"status": "error", "message": msg}), 400

    target_chat = data.get("telegram_chat_id") or ""
    telegram_client.send_message_with_markup(
        target_chat,
        f"❌ <b>[WEB ADMIN ĐÃ TỪ CHỐI PHIẾU NHẬP]</b>\n🧾 Mã phiếu: <code>{data.get('request_code')}</code>\n👤 Người xử lý: {admin_name}"
    )
    return jsonify({"status": "success", "message": msg, "data": data}), 200

# ====================================================================
# 4. TƯƠNG TÁC HAI CHIỀU TELEGRAM (PHIẾU NHẬP + XÁC NHẬN + LONG POLLING)
# ====================================================================

import threading as _threading
_draft_lock = _threading.Lock()
_telegram_restock_drafts = {}

def _build_restock_preview(prod: dict, qty: int, notes: str) -> tuple:
    cur_stock = int(prod.get("current_stock") or 0)
    unit = prod.get("unit") or "Cái"
    after_stock = cur_stock + qty
    text = (
        f"📋 <b>XÁC NHẬN PHIẾU NHẬP HÀNG (GỬI WEB ADMIN)</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📦 <b>Sản phẩm:</b> {prod['product_name']}\n"
        f"🔖 <b>Mã SKU:</b> <code>{prod['sku']}</code>\n"
        f"📊 <b>Tồn hiện tại:</b> {cur_stock} {unit}\n"
        f"➕ <b>Số lượng nhập thêm:</b> <b>+{qty} {unit}</b>\n"
        f"📈 <b>Tồn dự kiến sau duyệt:</b> <b>{after_stock} {unit}</b>\n"
        f"📝 <b>Ghi chú:</b> <i>{notes}</i>\n"
        f"──────────────────────\n"
        f"👉 Bấm <b>Xác nhận gửi</b> để chuyển phiếu về Web Admin duyệt &amp; đồng bộ kho."
    )
    kb = [
        [{"text": f"✅ Xác nhận gửi phiếu (+{qty} {unit}) về Web Admin", "callback_data": f"submit_restock_{prod['id']}_{qty}"}],
        [
            {"text": "✏️ Chọn lại số lượng", "callback_data": f"order_{prod['id']}"},
            {"text": "❌ Hủy phiếu", "callback_data": "cancel_restock"}
        ]
    ]
    return text, kb


def process_telegram_callback(cb: dict) -> dict:
    """Xử lý sự kiện bấm nút trên Telegram (dùng chung cho Webhook và Long Polling)"""
    cb_id = cb.get("id", "")
    user = cb.get("from", {})
    user_name = user.get("first_name") or user.get("username") or "Quản trị viên"
    cb_data = cb.get("data", "")
    msg_obj = cb.get("message", {})
    msg_id = str(msg_obj.get("message_id", ""))
    chat_id = str(msg_obj.get("chat", {}).get("id", ""))

    resp_text = "Đã ghi nhận thao tác của bạn."
    action_result = {"action": "unknown"}

    if cb_data.startswith("ack_"):
        try:
            p_id = int(cb_data.split("_")[1])
        except (IndexError, ValueError):
            p_id = None
        db_manager.acknowledge_alert(
            message_id=msg_id,
            acknowledged_by=user_name,
            product_id=p_id,
            status="ACKNOWLEDGED"
        )
        resp_text = f"✅ Đã xác nhận đã xem cảnh báo (sản phẩm #{p_id}) và thông báo lên Web Admin!"
        action_result = {"action": "ack", "product_id": p_id, "by": user_name}
        logger.info(f"[Telegram Callback] '{user_name}' xác nhận đã xem cảnh báo #{p_id} (msg_id={msg_id})")
        if chat_id and msg_id.isdigit() and p_id:
            telegram_client.edit_message_reply_markup(chat_id, msg_id, [[
                {"text": f"✅ Đã xác nhận ({user_name})", "callback_data": "done_ack"},
                {"text": "📦 Tạo phiếu nhập hàng", "callback_data": f"order_{p_id}"}
            ]])

    elif cb_data.startswith("order_"):
        try:
            p_id = int(cb_data.split("_")[1])
        except (IndexError, ValueError):
            p_id = None

        if p_id:
            products = db_manager.get_products_with_current_stock()
            prod = next((p for p in products if p["id"] == p_id), None)
            if prod:
                min_th = int(prod.get("min_threshold") or 10)
                cur_stock = int(prod.get("current_stock") or 0)
                suggested_qty = max(min_th * 2, 20)
                unit = prod.get("unit") or "Cái"
                form_text = (
                    f"📦 <b>PHIẾU TẠO ĐƠN NHẬP HÀNG</b>\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"🏷️ <b>Sản phẩm:</b> {prod['product_name']}\n"
                    f"🔖 <b>Mã SKU:</b> <code>{prod['sku']}</code>\n"
                    f"📊 <b>Tồn hiện tại:</b> <b>{cur_stock} {unit}</b> (Ngưỡng tối thiểu: {min_th} {unit})\n"
                    f"💡 <b>Đề xuất nhập:</b> +{suggested_qty} {unit}\n"
                    f"──────────────────────\n"
                    f"✍️ <i>Chọn nhanh số lượng bên dưới, HOẶC nhắn trực tiếp số lượng &amp; ghi chú</i>\n"
                    f"<i>(Ví dụ nhắn: <code>35</code> hoặc <code>35 - Nhập gấp kho tổng</code>)</i>"
                )
                form_kb = [
                    [
                        {"text": f"+10 {unit}", "callback_data": f"preset_qty_{p_id}_10"},
                        {"text": f"+20 {unit}", "callback_data": f"preset_qty_{p_id}_20"},
                        {"text": f"+50 {unit}", "callback_data": f"preset_qty_{p_id}_50"},
                        {"text": f"+100 {unit}", "callback_data": f"preset_qty_{p_id}_100"},
                    ],
                    [{"text": "❌ Đóng", "callback_data": "cancel_restock"}]
                ]
                _, form_msg_id = telegram_client.send_message_with_markup(chat_id, form_text, form_kb)
                with _draft_lock:
                    _telegram_restock_drafts[chat_id] = {
                        "product_id": p_id,
                        "alert_msg_id": msg_id,
                        "form_msg_id": form_msg_id,
                        "quantity": suggested_qty,
                        "notes": "Nhập bổ sung từ Telegram"
                    }
                resp_text = "📋 Đã mở biểu mẫu nhập hàng ngay trên Telegram!"
                action_result = {"action": "open_form", "product_id": p_id}
            else:
                resp_text = "⚠️ Không tìm thấy sản phẩm trong kho."

    elif cb_data.startswith("preset_qty_"):
        parts = cb_data.split("_")
        try:
            p_id = int(parts[2])
            qty = int(parts[3])
        except (IndexError, ValueError):
            p_id, qty = None, 0

        if p_id and qty > 0:
            products = db_manager.get_products_with_current_stock()
            prod = next((p for p in products if p["id"] == p_id), None)
            if prod:
                with _draft_lock:
                    draft = _telegram_restock_drafts.get(chat_id, {})
                    notes = draft.get("notes") or "Nhập bổ sung từ Telegram"
                    _telegram_restock_drafts[chat_id] = {
                        "product_id": p_id,
                        "alert_msg_id": draft.get("alert_msg_id") or msg_id,
                        "form_msg_id": msg_id,
                        "quantity": qty,
                        "notes": notes
                    }
                preview_text, preview_kb = _build_restock_preview(prod, qty, notes)
                telegram_client.edit_message_text(chat_id, msg_id, preview_text, preview_kb)
                resp_text = f"Đã chọn +{qty} {prod['unit']}. Hãy bấm 'Xác nhận gửi phiếu'!"
                action_result = {"action": "preview", "product_id": p_id, "quantity": qty}

    elif cb_data.startswith("submit_restock_"):
        parts = cb_data.split("_")
        try:
            p_id = int(parts[2])
            qty = int(parts[3])
        except (IndexError, ValueError):
            p_id, qty = None, 0

        if p_id and qty > 0:
            with _draft_lock:
                draft = _telegram_restock_drafts.pop(chat_id, {})
            notes = draft.get("notes") or "Phiếu nhập hàng từ Telegram"
            alert_msg_id = draft.get("alert_msg_id") or msg_id

            ok, msg, req_data = db_manager.create_restock_request(
                product_id=p_id,
                quantity=qty,
                notes=notes,
                requested_by=user_name,
                telegram_chat_id=chat_id,
                telegram_message_id=alert_msg_id
            )
            if ok:
                unit = req_data.get("unit", "")
                sent_text = (
                    f"📤 <b>ĐÃ GỬI PHIẾU NHẬP VỀ WEB ADMIN</b>\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"🧾 <b>Mã phiếu:</b> <code>{req_data['request_code']}</code>\n"
                    f"📦 <b>Sản phẩm:</b> {req_data['product_name']}\n"
                    f"➕ <b>Số lượng đề nghị:</b> <b>+{qty} {unit}</b>\n"
                    f"📝 <b>Ghi chú:</b> <i>{notes}</i>\n"
                    f"⏳ <b>Trạng thái:</b> Chờ Admin trên Web xác nhận mới đồng bộ kho!"
                )
                telegram_client.edit_message_text(chat_id, msg_id, sent_text, [])
                resp_text = f"✅ Đã gửi phiếu {req_data['request_code']} (+{qty} {unit}) về Web Admin chờ duyệt!"
                action_result = {"action": "submitted_pending", "request_code": req_data["request_code"], "product_id": p_id, "quantity": qty}
            else:
                resp_text = f"⚠️ Lỗi tạo phiếu: {msg}"

    elif cb_data == "cancel_restock":
        with _draft_lock:
            _telegram_restock_drafts.pop(chat_id, None)
        telegram_client.edit_message_text(chat_id, msg_id, "❌ <i>Đã hủy thao tác tạo phiếu nhập hàng.</i>", [])
        resp_text = "Đã hủy phiếu nhập."
        action_result = {"action": "cancelled"}

    elif cb_data in ("done_ack", "done_order"):
        resp_text = "✅ Thao tác này đã được ghi nhận rồi!"

    if cb_id:
        telegram_client.answer_callback_query(cb_id, resp_text, show_alert=True)

    return action_result


def process_telegram_text_message(msg: dict):
    """Nhận số lượng + ghi chú nhập tay từ quản lý trên Telegram khi đang mở phiếu nhập"""
    chat_id = str(msg.get("chat", {}).get("id", ""))
    text = str(msg.get("text") or "").strip()
    if not chat_id or not text:
        return

    with _draft_lock:
        draft = _telegram_restock_drafts.get(chat_id)
    if not draft:
        return

    # Phân tích định dạng: "35" hoặc "35 - Nhập gấp kho tổng" hoặc "35 Nhập gấp"
    import re
    m = re.match(r"^\s*(\d+)(?:\s*[-:,]?\s*(.*))?$", text)
    if not m:
        telegram_client.send_message_with_markup(
            chat_id,
            "⚠️ Vui lòng nhập số lượng hợp lệ (ví dụ: <code>30</code> hoặc <code>30 - Nhập từ NCC A</code>)."
        )
        return

    qty = int(m.group(1))
    if qty <= 0 or qty > 100000:
        telegram_client.send_message_with_markup(chat_id, "⚠️ Số lượng nhập phải từ 1 đến 100.000.")
        return

    notes = (m.group(2) or "").strip() or "Nhập bổ sung từ Telegram"
    p_id = int(draft["product_id"])
    products = db_manager.get_products_with_current_stock()
    prod = next((p for p in products if p["id"] == p_id), None)
    if not prod:
        return

    with _draft_lock:
        draft["quantity"] = qty
        draft["notes"] = notes
        _telegram_restock_drafts[chat_id] = draft

    preview_text, preview_kb = _build_restock_preview(prod, qty, notes)
    telegram_client.send_message_with_markup(chat_id, preview_text, preview_kb)


@app.route("/telegram-webhook", methods=["POST"])
def telegram_webhook():
    """Xử lý phản hồi từ nút bấm Inline Keyboard trên Telegram"""
    update = request.get_json(force=True, silent=True) or {}
    if "callback_query" in update:
        result = process_telegram_callback(update["callback_query"])
        return jsonify({"status": "ok", "result": result}), 200
    if "message" in update:
        process_telegram_text_message(update["message"])
        return jsonify({"status": "ok"}), 200
    return jsonify({"status": "ignored"}), 200


def _telegram_polling_loop():
    """
    Luồng nền Long Polling (getUpdates) để nhận sự kiện bấm nút & nhập số lượng từ Telegram
    ngay cả khi chạy ở localhost (không cần mở port hay cài ngrok).
    """
    import time
    import requests as req

    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        return

    base_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
    session = req.Session()

    # Gỡ webhook cũ (nếu có) để getUpdates hoạt động không bị lỗi HTTP 409 Conflict
    try:
        session.post(f"{base_url}/deleteWebhook", json={"drop_pending_updates": False}, timeout=5)
        logger.info("[Telegram Listener] Đã kích hoạt chế độ nhận phản hồi hai chiều (Long Polling) từ Telegram!")
    except Exception as e:
        logger.warning(f"[Telegram Listener] Không thể xóa webhook cũ: {e}")

    offset = None
    while True:
        try:
            params = {"timeout": 15, "allowed_updates": '["callback_query", "message"]'}
            if offset is not None:
                params["offset"] = offset
            resp = session.get(f"{base_url}/getUpdates", params=params, timeout=(3.5, 20))
            if resp.status_code == 200:
                data = resp.json()
                for upd in data.get("result", []):
                    offset = upd["update_id"] + 1
                    if "callback_query" in upd:
                        process_telegram_callback(upd["callback_query"])
                    elif "message" in upd:
                        process_telegram_text_message(upd["message"])
            elif resp.status_code == 409:
                session.post(f"{base_url}/deleteWebhook", json={"drop_pending_updates": False}, timeout=5)
                time.sleep(2)
            else:
                time.sleep(3)
        except Exception:
            time.sleep(4)


def start_web_server():
    """Khởi động toàn bộ máy chủ Web (Client + Server Dashboard) + Telegram Listener"""
    import threading
    t = threading.Thread(target=_telegram_polling_loop, daemon=True)
    t.start()

    logger.info("====================================================================")
    logger.info(f"[*] KHỞI ĐỘNG HỆ THỐNG MÁY CHỦ WEB TẠI: http://localhost:{WEBHOOK_PORT}")
    logger.info(f"👉 1. Web Client (Khách hàng mua hàng):     http://localhost:{WEBHOOK_PORT}/")
    logger.info(f"👉 2. Web Server (Quản trị kiểm kê & AI):   http://localhost:{WEBHOOK_PORT}/admin")
    logger.info("====================================================================")
    app.run(host="0.0.0.0", port=WEBHOOK_PORT, debug=False)

if __name__ == "__main__":
    start_web_server()
