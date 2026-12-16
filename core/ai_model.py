"""
core/ai_model.py: Phân hệ Tiền xử lý dữ liệu và Trí tuệ nhân tạo (Data & AI)
- Tiền xử lý dữ liệu với Pandas: Làm sạch, chuẩn hóa timestamp, tính toán burn rate.
- Mô hình Hồi quy tuyến tính Scikit-learn (Linear Regression): Dự báo giao điểm Count = 0.
- Xử lý thông minh chu kỳ quan sát (Time-normalization & Observation window):
  + Tránh sai số ngoại suy khi sản phẩm mới tạo hoặc mua vài món trong ngày (không bị chia cho số giây).
  + Kiểm soát ngưỡng an toàn tuyệt đối tránh cảnh báo giả khi tồn kho còn dồi dào.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Any
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from config import ALERT_THRESHOLD_DAYS
from core.logger import logger

class InventoryAIPredictor:
    """Xử lý và dự đoán thời gian cạn kiệt hàng hóa bằng mô hình học máy"""

    def __init__(self, alert_threshold_days: float = ALERT_THRESHOLD_DAYS):
        self.alert_threshold_days = alert_threshold_days

    def preprocess_product_data(self, df_product: pd.DataFrame) -> pd.DataFrame:
        """
        Tiền xử lý dữ liệu cho từng sản phẩm:
        1. Chuyển đổi timestamp thành chuẩn datetime.
        2. Loại bỏ các giá trị trùng lặp hoặc bản ghi khuyết thiếu.
        3. Sắp xếp thứ tự thời gian tăng dần.
        4. Chuẩn hóa trục thời gian thành số ngày trôi qua (days_elapsed).
        """
        df = df_product.copy()
        
        # 1. Chuẩn hóa cột timestamp
        df['record_timestamp'] = pd.to_datetime(df['record_timestamp'])
        
        # 2. Làm sạch: Loại bỏ bản ghi thiếu giá trị quan trọng
        df = df.dropna(subset=['record_timestamp', 'stock_count'])
        
        # 3. Ép kiểu dữ liệu tồn kho sang số nguyên không âm
        df['stock_count'] = pd.to_numeric(df['stock_count'], errors='coerce').fillna(0)
        df['stock_count'] = df['stock_count'].clip(lower=0)
        
        # 4. Sắp xếp theo trình tự thời gian (dùng mergesort để giữ thứ tự id khi cùng giây)
        df = df.sort_values(by='record_timestamp', ascending=True, kind='mergesort').reset_index(drop=True)
        
        # 5. Tính trục thời gian tương đối (ngày tính từ mốc đầu tiên trong chuỗi dữ liệu)
        start_time = df['record_timestamp'].min()
        df['days_elapsed'] = (df['record_timestamp'] - start_time).dt.total_seconds() / 86400.0

        return df

    def predict_product_stockout(self, df_product: pd.DataFrame) -> Dict[str, Any]:
        """
        Áp dụng mô hình Hồi quy tuyến tính (Linear Regression) từ scikit-learn
        kết hợp kỹ thuật chuẩn hóa thời gian quan sát thực tế (Time Normalization)
        để tìm ra mốc cạn kiệt Count = 0 chính xác nhất.
        """
        cleaned_df = self.preprocess_product_data(df_product)
        
        product_info = cleaned_df.iloc[-1]
        product_id = int(product_info.get('product_id', 0))
        product_name = str(product_info.get('product_name', 'Chưa đặt tên'))
        sku = str(product_info.get('sku', f'SKU-{product_id}'))
        unit = str(product_info.get('unit', 'Cái'))
        min_threshold = int(product_info.get('min_threshold', 10))
        current_stock = float(product_info['stock_count'])
        latest_timestamp = product_info['record_timestamp']
        first_timestamp = cleaned_df['record_timestamp'].iloc[0]
        initial_stock = float(cleaned_df['stock_count'].iloc[0])

        # Tính tổng thời gian quan sát của sản phẩm này (tính theo ngày)
        total_time_span_days = (latest_timestamp - first_timestamp).total_seconds() / 86400.0

        # Nếu chỉ có 1 bản ghi duy nhất (vừa khởi tạo sản phẩm, chưa có bất kỳ giao dịch nào)
        if len(cleaned_df) < 2:
            return {
                "product_id": int(product_id),
                "sku": str(sku),
                "product_name": str(product_name),
                "unit": str(unit),
                "current_stock": float(current_stock),
                "burn_rate": 0.0,
                "days_remaining": 999.0,
                "stockout_date": "Hàng mới nhập kho",
                "r2_score": 1.0,
                "is_alert": False,
                "status_note": "Hàng mới tạo, chưa phát sinh xuất kho"
            }

        # ====================================================================
        # TRƯỜNG HỢP 1: Quan sát trong thời gian ngắn (< 1 ngày, ví dụ mua vài món sau khi tạo)
        # TRÁNH LỖI PHÓNG ĐẠI: Không lấy số lượng tiêu hao chia cho vài giây/vài phút!
        # Chuẩn hóa tốc độ tiêu thụ theo ngày thực tế (Daily Burn Rate = Tổng tiêu hao trong ngày)
        # ====================================================================
        if total_time_span_days < 1.0:
            total_consumed = max(0.0, initial_stock - current_stock)
            
            if total_consumed <= 0:
                burn_rate = 0.0
                days_remaining = 999.0
                stockout_date_str = "Tồn kho ổn định"
                is_alert = False
                status_note = "Tồn kho chưa giảm"
            else:
                # Tốc độ tiêu thụ trung bình trong ngày đầu = số lượng đã tiêu hao hôm nay
                burn_rate = float(round(total_consumed, 2))
                days_remaining = float(round(current_stock / burn_rate, 2)) if burn_rate > 0 else 999.0
                
                projected_date = latest_timestamp + timedelta(days=days_remaining)
                stockout_date_str = projected_date.strftime("%d/%m/%Y %H:%M")

                # CẢNH BÁO CHỈ KÍCH HOẠT KHI:
                # 1. Số ngày còn lại <= ngưỡng (ví dụ <= 3 ngày)
                # 2. VÀ Lượng tồn kho thực tế đã nằm trong vùng nguy hiểm (<= max(min_threshold * 2, burn_rate * ngưỡng))
                is_danger_stock = current_stock <= max(min_threshold * 2.0, burn_rate * self.alert_threshold_days)
                is_alert = bool(days_remaining <= self.alert_threshold_days and is_danger_stock)
                
                if is_alert:
                    status_note = f"Cảnh báo: Hết hàng sau ~{days_remaining:.1f} ngày"
                else:
                    status_note = f"Tồn kho an toàn (tiêu thụ ~{burn_rate} {unit}/ngày, còn ~{days_remaining:.1f} ngày)"

            result = {
                "product_id": int(product_id),
                "sku": str(sku),
                "product_name": str(product_name),
                "unit": str(unit),
                "current_stock": float(current_stock),
                "burn_rate": float(burn_rate),
                "days_remaining": float(days_remaining),
                "stockout_date": str(stockout_date_str),
                "r2_score": 1.0,
                "is_alert": bool(is_alert),
                "status_note": str(status_note)
            }
            logger.info(
                f"[AI Prediction (Trong ngày)] SKU: {sku} | Tồn hiện tại: {current_stock} {unit} | "
                f"Burn Rate: {burn_rate} {unit}/ngày | Còn lại: {days_remaining} ngày | Cảnh báo: {'[BÁO ĐỘNG]' if is_alert else '[OK]'}"
            )
            return result

        # ====================================================================
        # TRƯỜNG HỢP 2: Dữ liệu lịch sử nhiều ngày (>= 1.0 ngày)
        # Áp dụng Hồi quy tuyến tính Scikit-learn (Linear Regression)
        # ====================================================================
        X = cleaned_df[['days_elapsed']].values
        y = cleaned_df['stock_count'].values

        model = LinearRegression()
        model.fit(X, y)

        slope = float(model.coef_[0])
        intercept = float(model.intercept_)

        y_pred = model.predict(X)
        r2 = float(r2_score(y, y_pred)) if len(y) > 2 else 1.0

        current_day_marker = float(cleaned_df['days_elapsed'].iloc[-1])

        if slope >= 0:
            burn_rate = 0.0
            days_remaining = 999.0
            stockout_date_str = "Hàng đang tăng/ổn định"
            is_alert = False
            status_note = "Tồn kho an toàn, không có xu hướng giảm"
        else:
            burn_rate = abs(slope)
            t_zero = -intercept / slope
            days_remaining = max(0.0, t_zero - current_day_marker)

            projected_date = latest_timestamp + timedelta(days=days_remaining)
            stockout_date_str = projected_date.strftime("%d/%m/%Y %H:%M")

            is_danger_stock = current_stock <= max(min_threshold * 2.5, burn_rate * self.alert_threshold_days)
            is_alert = bool(days_remaining <= self.alert_threshold_days and is_danger_stock)
            status_note = f"Cảnh báo: Hết hàng sau ~{days_remaining:.1f} ngày" if is_alert else "Tồn kho bình thường"

        result = {
            "product_id": int(product_id),
            "sku": str(sku),
            "product_name": str(product_name),
            "unit": str(unit),
            "current_stock": float(current_stock),
            "burn_rate": float(round(burn_rate, 2)),
            "days_remaining": float(round(days_remaining, 2)),
            "stockout_date": str(stockout_date_str),
            "r2_score": float(round(max(0.0, r2), 4)),
            "is_alert": bool(is_alert),
            "status_note": str(status_note)
        }

        logger.info(
            f"[AI Prediction (Hồi quy)] SKU: {sku} | Tồn hiện tại: {current_stock} {unit} | "
            f"Burn Rate: {result['burn_rate']} {unit}/ngày | Còn lại: {result['days_remaining']} ngày | "
            f"R2: {result['r2_score']} | Cảnh báo: {'[BÁO ĐỘNG]' if is_alert else '[OK]'}"
        )
        return result

    def analyze_all_products(self, df_all: pd.DataFrame) -> List[Dict[str, Any]]:
        """Duyệt qua từng nhóm sản phẩm trong DataFrame và thực hiện dự đoán"""
        results = []
        if df_all.empty:
            logger.warning("DataFrame rỗng, không có dữ liệu để phân tích.")
            return results

        group_col = 'product_id' if 'product_id' in df_all.columns else 'sku'
        grouped = df_all.groupby(group_col)

        for _, group in grouped:
            prediction = self.predict_product_stockout(group)
            results.append(prediction)

        return results

ai_predictor = InventoryAIPredictor()
