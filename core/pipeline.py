"""
core/pipeline.py: Điều phối toàn bộ quy trình từ dữ liệu -> AI -> API cảnh báo
"""

import threading
from typing import Dict, Any, List
import pandas as pd
from core.logger import logger
from core.database import db_manager
from core.ai_model import ai_predictor
from core.telegram_client import telegram_client

class AlertPipeline:
    """Đường ống thực thi dự đoán và bắn cảnh báo sớm"""

    def __init__(self):
        self.db = db_manager
        self.ai = ai_predictor
        self.network = telegram_client

    def run(self, custom_df: pd.DataFrame = None) -> Dict[str, Any]:
        """
        Khởi chạy toàn bộ luồng xử lý:
        1. Lấy dữ liệu (từ Database, CSV hoặc DataFrame truyền vào từ watcher)
        2. Huấn luyện mô hình AI & dự đoán mốc cạn kiệt (Count = 0)
        3. Lọc các sản phẩm vi phạm ngưỡng cảnh báo (<= X ngày)
        4. Bắn API qua mạng tới Telegram Bot kèm nút xác nhận
        5. Ghi log kết quả và lưu vào Database
        """
        logger.info("================ BẮT ĐẦU CHU TRÌNH DỰ ĐOÁN & CẢNH BÁO ================")
        
        # 1. Thu thập dữ liệu
        if custom_df is not None and not custom_df.empty:
            df = custom_df
            logger.info(f"Sử dụng dữ liệu đầu vào tùy chỉnh ({len(df)} dòng).")
        else:
            df = self.db.fetch_inventory_data()

        if df.empty:
            logger.warning("Không tìm thấy dữ liệu nào để phân tích.")
            return {"status": "no_data", "total": 0, "alerts": 0}

        # 2. Chạy thuật toán AI
        predictions: List[Dict[str, Any]] = self.ai.analyze_all_products(df)
        total_products = len(predictions)
        
        # 3. Lọc các mặt hàng cần cảnh báo
        alert_items = [p for p in predictions if p.get("is_alert")]
        logger.info(f"Phân tích hoàn tất {total_products} sản phẩm. Phát hiện {len(alert_items)} mặt hàng cần cảnh báo khẩn!")

        sent_count = 0
        # 4. Gửi cảnh báo qua RESTful API HTTPS
        for item in alert_items:
            sku = item["sku"]
            logger.info(f"Đang kích hoạt quy trình gửi cảnh báo API cho SKU: {sku}...")
            
            success, status_code, message_id = self.network.send_stock_alert(item)
            
            # 5. Ghi log vào cơ sở dữ liệu
            if success:
                sent_count += 1
                self.db.log_alert_sent(
                    product_id=item["product_id"],
                    burn_rate=item["burn_rate"],
                    days_remaining=item["days_remaining"],
                    http_status_code=status_code,
                    telegram_message_id=message_id
                )
            else:
                logger.error(f"Gửi cảnh báo qua API thất bại cho SKU: {sku} (Status Code: {status_code})")

        logger.info(f"================ KẾT THÚC CHU TRÌNH: Đã phát {sent_count}/{len(alert_items)} cảnh báo ================")
        
        return {
            "status": "success",
            "total_products": total_products,
            "alerts_detected": len(alert_items),
            "alerts_sent": sent_count,
            "details": predictions
        }

    def check_single_product_after_activity(self, product_id: int, send_alert: bool = True,
                                            async_telegram: bool = False) -> Dict[str, Any]:
        """
        Kích hoạt AI kiểm tra ngay một sản phẩm cụ thể sau khi khách đặt mua hoặc kiểm kê kho
        Nếu chạm ngưỡng nguy cơ (và send_alert=True) -> Bắn cảnh báo ngay lập tức!
        Nếu async_telegram=True -> Trả kết quả AI ngay cho Web (< 50ms) và gửi Telegram chạy ngầm để Web không bị xoay chờ.
        """
        try:
            df_all = self.db.fetch_inventory_data()
            if df_all.empty:
                return {"alert_triggered": False, "reason": "No data"}

            df_product = df_all[df_all["product_id"] == product_id]
            if df_product.empty:
                return {"alert_triggered": False, "reason": "Product not found"}

            prediction = self.ai.predict_product_stockout(df_product)

            def _send_telegram_task():
                try:
                    success, status_code, message_id = self.network.send_stock_alert(prediction)
                    if success:
                        self.db.log_alert_sent(
                            product_id=prediction["product_id"],
                            burn_rate=prediction["burn_rate"],
                            days_remaining=prediction["days_remaining"],
                            http_status_code=status_code,
                            telegram_message_id=message_id
                        )
                except Exception as te:
                    logger.error(f"Lỗi luồng gửi Telegram nền: {te}")

            alert_triggered = False
            if send_alert and prediction.get("is_alert"):
                logger.info(f"[Đơn hàng kích hoạt cảnh báo] SKU: {prediction['sku']} chạm ngưỡng cảnh báo ({prediction['days_remaining']} ngày)!")
                if async_telegram:
                    alert_triggered = True
                    threading.Thread(target=_send_telegram_task, daemon=True).start()
                else:
                    success, status_code, message_id = self.network.send_stock_alert(prediction)
                    if success:
                        alert_triggered = True
                        self.db.log_alert_sent(
                            product_id=prediction["product_id"],
                            burn_rate=prediction["burn_rate"],
                            days_remaining=prediction["days_remaining"],
                            http_status_code=status_code,
                            telegram_message_id=message_id
                        )

            return {
                "alert_triggered": alert_triggered,
                "prediction": prediction
            }
        except Exception as e:
            logger.error(f"Lỗi khi kiểm tra AI sau đơn hàng: {e}")
            return {"alert_triggered": False, "error": str(e)}

pipeline = AlertPipeline()
