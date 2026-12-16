"""
web_app.py: Máy chủ Web tích hợp 2 giao diện:
1. Web Client (http://localhost:5000/): Khách hàng xem sản phẩm và đặt mua hàng
2. Web Server Admin (http://localhost:5000/admin): Quản trị viên theo dõi đơn hàng, kiểm kê kho, thêm sản phẩm mới và hệ thống AI tự động cảnh báo qua Telegram
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for
from datetime import datetime
from config import WEBHOOK_HOST, WEBHOOK_PORT, TELEGRAM_BOT_TOKEN
from core.logger import logger
from core.database import db_manager
from core.ai_model import ai_predictor
from core.telegram_client import telegram_client
from core.pipeline import pipeline

app = Flask(__name__, template_folder="templates")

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

@app.route("/admin", methods=["GET"])
def admin_dashboard():
    """Giao diện Web Server / Admin: Quản lý kiểm kê kho và hệ thống AI giám sát"""
    return render_template("admin.html")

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
            clean_products.append(p_dict)
            
        return jsonify({"status": "success", "data": clean_products}), 200
    except Exception as e:
        logger.error(f"[API Products Error] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/order", methods=["POST"])
def api_create_order():
    """
    Tiếp nhận đơn mua hàng từ Web Client:
    1. Kiểm tra tồn kho & trừ số lượng trong Database
    2. Ghi nhận đơn hàng vào bảng orders
    3. Tự động kích hoạt AI phân tích lại chuỗi tiêu thụ
    4. Nếu chạm ngưỡng nguy hiểm, AI tự động BẮN CẢNH BÁO TELEGRAM NGAY LẬP TỨC!
    """
    data = request.get_json(force=True, silent=True) or {}
    product_id = data.get("product_id")
    customer_name = str(data.get("customer_name") or "Khách vãng lai").strip()
    customer_phone = str(data.get("customer_phone") or "").strip()
    try:
        quantity = int(data.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1

    if not product_id or quantity <= 0:
        return jsonify({"status": "error", "message": "Thông tin đặt hàng không hợp lệ"}), 400

    logger.info(f"[Web Client] Nhận yêu cầu mua {quantity} sản phẩm #{product_id} từ '{customer_name}'")

    # 1. Trừ tồn kho và ghi đơn
    success, msg, order_data = db_manager.create_customer_order(
        product_id=int(product_id),
        customer_name=customer_name,
        customer_phone=customer_phone,
        quantity=quantity
    )

    if not success:
        return jsonify({"status": "error", "message": msg}), 400

    # 2. Kích hoạt AI phân tích tốc độ tiêu thụ sau khi xuất kho
    logger.info(f"[*] Đang kích hoạt mô hình AI đánh giá nguy cơ cạn kiệt cho sản phẩm #{product_id}...")
    ai_check = pipeline.check_single_product_after_activity(int(product_id))

    return jsonify({
        "status": "success",
        "message": msg,
        "order": order_data,
        "ai_alert": ai_check
    }), 200

# ====================================================================
# 3. CÁC API DÀNH CHO WEB SERVER / ADMIN (KIỂM KÊ & AI & THÊM SẢN PHẨM)
# ====================================================================

@app.route("/api/products/add", methods=["POST"])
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
        image_icon=image_icon
    )

    if success:
        return jsonify({"status": "success", "message": msg, "product": new_prod}), 200
    else:
        return jsonify({"status": "error", "message": msg}), 400

@app.route("/api/admin/predictions", methods=["GET"])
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

@app.route("/api/admin/orders", methods=["GET"])
def api_admin_orders():
    """Lấy danh sách các đơn hàng mới nhất từ Web Client"""
    orders = db_manager.get_recent_orders(limit=25)
    for o in orders:
        if o.get("total_price") is not None:
            o["total_price"] = float(o["total_price"])
    return jsonify({"status": "success", "data": orders}), 200

@app.route("/api/inventory/update", methods=["POST"])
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
        # Kích hoạt lại AI sau kiểm kê
        ai_check = pipeline.check_single_product_after_activity(product_id)
        return jsonify({"status": "success", "message": "Cập nhật kiểm kê thành công", "ai_check": ai_check}), 200
    else:
        return jsonify({"status": "error", "message": "Không thể cập nhật kiểm kê"}), 500

@app.route("/api/inventory/restock", methods=["POST"])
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
def api_ai_scan():
    """Chạy quét toàn diện AI cho tất cả sản phẩm và bắn cảnh báo sớm qua Telegram"""
    result = pipeline.run()
    return jsonify(result), 200

@app.route("/api/ai/alert-product/<int:product_id>", methods=["POST"])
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

# ====================================================================
# 4. TƯƠNG TÁC HAI CHIỀU TELEGRAM WEBHOOK
# ====================================================================

@app.route("/telegram-webhook", methods=["POST"])
def telegram_webhook():
    """Xử lý phản hồi từ nút bấm Inline Keyboard trên Telegram"""
    update = request.get_json(force=True, silent=True) or {}
    if "callback_query" in update:
        cb = update["callback_query"]
        cb_id = cb.get("id")
        user = cb.get("from", {})
        user_name = user.get("first_name", "Quản trị viên")
        cb_data = cb.get("data", "")
        msg_id = str(cb.get("message", {}).get("message_id", ""))

        if cb_data.startswith("ack_"):
            p_id = cb_data.split("_")[1]
            db_manager.acknowledge_alert(message_id=msg_id, acknowledged_by=user_name)
            resp_text = f"✅ Đã tiếp nhận cảnh báo sản phẩm #{p_id}!"
        else:
            resp_text = "Đã ghi nhận thao tác của bạn."

        if TELEGRAM_BOT_TOKEN and TELEGRAM_BOT_TOKEN != "YOUR_TELEGRAM_BOT_TOKEN_HERE":
            try:
                import requests
                requests.post(
                    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/answerCallbackQuery",
                    json={"callback_query_id": cb_id, "text": resp_text, "show_alert": True},
                    timeout=5
                )
            except Exception as e:
                logger.error(f"[Webhook Error] {e}")

        return jsonify({"status": "ok"}), 200
    return jsonify({"status": "ignored"}), 200

def start_web_server():
    """Khởi động toàn bộ máy chủ Web (Client + Server Dashboard)"""
    logger.info("====================================================================")
    logger.info(f"[*] KHỞI ĐỘNG HỆ THỐNG MÁY CHỦ WEB TẠI: http://localhost:{WEBHOOK_PORT}")
    logger.info(f"👉 1. Web Client (Khách hàng mua hàng):     http://localhost:{WEBHOOK_PORT}/")
    logger.info(f"👉 2. Web Server (Quản trị kiểm kê & AI):   http://localhost:{WEBHOOK_PORT}/admin")
    logger.info("====================================================================")
    app.run(host="0.0.0.0", port=WEBHOOK_PORT, debug=False)

if __name__ == "__main__":
    start_web_server()
