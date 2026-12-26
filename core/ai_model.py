"""
core/ai_model.py: Phân hệ Tiền xử lý dữ liệu và Trí tuệ nhân tạo (Data & AI)
- Tiền xử lý dữ liệu với Pandas: Làm sạch, chuẩn hóa timestamp, tính toán burn rate.
- Mô hình Hồi quy tuyến tính Scikit-learn (Linear Regression): Dự báo giao điểm Count = 0.
- Xử lý thông minh chu kỳ quan sát (Time-normalization & Observation window):
  + Tránh sai số ngoại suy khi sản phẩm mới tạo hoặc mua vài món trong ngày (không bị chia cho số giây).
  + Kiểm soát ngưỡng an toàn tuyệt đối tránh cảnh báo giả khi tồn kho còn dồi dào.
"""

import math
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

    def _clean_base_df(self, df_product: pd.DataFrame) -> pd.DataFrame:
        """Làm sạch, chuẩn hóa timestamp và sắp xếp toàn bộ lịch sử tồn kho của sản phẩm"""
        df = df_product.copy()
        df['record_timestamp'] = pd.to_datetime(df['record_timestamp'])
        df = df.dropna(subset=['record_timestamp', 'stock_count'])
        df['stock_count'] = pd.to_numeric(df['stock_count'], errors='coerce').fillna(0).clip(lower=0)
        df = df.sort_values(by='record_timestamp', ascending=True, kind='mergesort').reset_index(drop=True)
        return df

    def preprocess_product_data(self, df_product: pd.DataFrame) -> pd.DataFrame:
        """
        Tiền xử lý dữ liệu cho từng sản phẩm (chu kỳ tiêu thụ hiện tại tính từ lần nhập gần nhất).
        """
        df = self._clean_base_df(df_product)

        if len(df) >= 2:
            diffs = df['stock_count'].diff()
            restock_indices = df.index[diffs > 0].tolist()
            if restock_indices:
                df = df.iloc[restock_indices[-1]:].reset_index(drop=True)

        start_time = df['record_timestamp'].min()
        df['days_elapsed'] = (df['record_timestamp'] - start_time).dt.total_seconds() / 86400.0
        return df

    def _estimate_burn_from_cumulative_history(self, full_df: pd.DataFrame) -> tuple:
        """
        Tính tốc độ tiêu thụ (Burn Rate) và R² từ toàn bộ lịch sử xuất bán trước đó
        bằng chuỗi tiêu thụ tích lũy (loại bỏ các bước nhảy nhập thêm hàng).
        """
        sales_drops = np.maximum(0.0, -full_df['stock_count'].diff().fillna(0.0).values)
        total_consumed = float(sales_drops.sum())
        if total_consumed <= 0:
            return 0.0, 1.0

        span_days = (full_df['record_timestamp'].iloc[-1] - full_df['record_timestamp'].iloc[0]).total_seconds() / 86400.0
        if span_days < 1.0:
            return round(total_consumed, 2), 1.0

        hist_df = full_df[['record_timestamp']].copy()
        hist_df['cum_consumed'] = np.cumsum(sales_drops)

        if span_days > 10.0:
            recent_cutoff = hist_df['record_timestamp'].iloc[-1] - timedelta(days=14)
            recent_hist = hist_df[hist_df['record_timestamp'] >= recent_cutoff].copy()
            if len(recent_hist) >= 2:
                r_span = (recent_hist['record_timestamp'].iloc[-1] - recent_hist['record_timestamp'].iloc[0]).total_seconds() / 86400.0
                if r_span >= 1.0 and float(recent_hist['cum_consumed'].iloc[-1] - recent_hist['cum_consumed'].iloc[0]) > 0:
                    hist_df = recent_hist

        daily_cum = hist_df.set_index('record_timestamp')['cum_consumed'].resample('1D').last().dropna()
        if len(daily_cum) >= 2:
            day_start = daily_cum.index.min()
            X = ((daily_cum.index - day_start).total_seconds() / 86400.0).values.reshape(-1, 1)
            y = daily_cum.values.astype(float)
        else:
            t0 = hist_df['record_timestamp'].min()
            X = ((hist_df['record_timestamp'] - t0).dt.total_seconds() / 86400.0).values.reshape(-1, 1)
            y = hist_df['cum_consumed'].values.astype(float)

        weights = np.exp(0.2 * np.arange(len(X), dtype=float))
        model = LinearRegression()
        model.fit(X, y, sample_weight=weights)

        slope = max(0.0, float(model.coef_[0]))
        y_pred = model.predict(X)
        r2 = float(r2_score(y, y_pred, sample_weight=weights)) if len(y) > 2 else 1.0

        daily_inc = np.maximum(0.0, np.diff(y))
        active_inc = daily_inc[daily_inc > 0]
        ema_burn = float(pd.Series(active_inc).ewm(alpha=0.5).mean().iloc[-1]) if len(active_inc) > 0 else 0.0

        if r2 < 0.70 and ema_burn > 0:
            burn_rate = 0.4 * slope + 0.6 * ema_burn if slope > 0 else ema_burn
        elif slope <= 0 and ema_burn > 0:
            burn_rate = ema_burn
        else:
            burn_rate = slope

        return round(float(burn_rate), 2), round(max(0.0, r2), 4)

    def predict_product_stockout(self, df_product: pd.DataFrame) -> Dict[str, Any]:
        """
        Áp dụng mô hình Hồi quy tuyến tính (Linear Regression) từ scikit-learn
        kết hợp chuẩn hóa chu kỳ theo ngày và kế thừa tốc độ tiêu thụ lịch sử
        khi sản phẩm vừa được nhập thêm hàng.
        """
        full_df = self._clean_base_df(df_product)
        cleaned_df = self.preprocess_product_data(full_df)
        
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

        # Tính tổng thời gian quan sát trong chu kỳ hiện tại (tính theo ngày)
        total_time_span_days = (latest_timestamp - first_timestamp).total_seconds() / 86400.0
        cycle_consumed = max(0.0, initial_stock - current_stock)

        # Nếu vừa nhập hàng (chu kỳ mới < 2 bản ghi hoặc chưa phát sinh bán mới) -> kế thừa Burn Rate từ lịch sử mua hàng trước đó
        if len(cleaned_df) < 2 or (total_time_span_days < 1.0 and cycle_consumed <= 0):
            hist_burn, hist_r2 = self._estimate_burn_from_cumulative_history(full_df)
            if current_stock <= 0:
                return {
                    "product_id": int(product_id),
                    "sku": str(sku),
                    "product_name": str(product_name),
                    "unit": str(unit),
                    "current_stock": float(current_stock),
                    "burn_rate": float(hist_burn),
                    "days_remaining": 0.0,
                    "stockout_date": "Đã hết hàng",
                    "r2_score": float(hist_r2),
                    "is_alert": True,
                    "status_note": "HẾT HÀNG - Cần nhập bổ sung ngay!"
                }
            if hist_burn > 0:
                days_remaining = round(current_stock / hist_burn, 2)
                projected_date = latest_timestamp + timedelta(days=days_remaining)
                stockout_date_str = projected_date.strftime("%d/%m/%Y %H:%M")
                is_below_min = current_stock <= min_threshold
                is_danger_stock = current_stock <= max(min_threshold * 2.5, hist_burn * self.alert_threshold_days)
                is_alert = bool(is_below_min or (days_remaining <= self.alert_threshold_days and is_danger_stock))
                if is_below_min and days_remaining > self.alert_threshold_days:
                    status_note = f"Cảnh báo: Tồn kho ({int(current_stock)}) dưới ngưỡng tối thiểu ({min_threshold})!"
                elif is_alert:
                    status_note = f"Cảnh báo: Hết hàng sau ~{days_remaining:.1f} ngày"
                else:
                    status_note = f"Tồn kho bình thường (theo tốc độ bán ~{hist_burn} {unit}/ngày)"
                return {
                    "product_id": int(product_id),
                    "sku": str(sku),
                    "product_name": str(product_name),
                    "unit": str(unit),
                    "current_stock": float(current_stock),
                    "burn_rate": float(hist_burn),
                    "days_remaining": float(days_remaining),
                    "stockout_date": str(stockout_date_str),
                    "r2_score": float(hist_r2),
                    "is_alert": bool(is_alert),
                    "status_note": str(status_note)
                }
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
                "is_alert": bool(current_stock <= min_threshold),
                "status_note": f"Cảnh báo: Tồn kho ({int(current_stock)}) dưới ngưỡng tối thiểu ({min_threshold})!" if current_stock <= min_threshold else "Hàng mới tạo, chưa phát sinh xuất kho"
            }

        # ====================================================================
        # TRƯỜNG HỢP 1: Quan sát trong thời gian ngắn (< 1 ngày, ví dụ mua vài món sau khi tạo)
        # TRÁNH LỖI PHÓNG ĐẠI: Không lấy số lượng tiêu hao chia cho vài giây/vài phút!
        # Chuẩn hóa tốc độ tiêu thụ theo ngày thực tế (Daily Burn Rate = Tổng tiêu hao trong ngày)
        # ====================================================================
        if total_time_span_days < 1.0:
            total_consumed = max(0.0, initial_stock - current_stock)
            
            if current_stock <= 0:
                burn_rate = float(round(max(total_consumed, 1.0), 2))
                days_remaining = 0.0
                stockout_date_str = "Đã hết hàng"
                is_alert = True
                status_note = "HẾT HÀNG - Cần nhập bổ sung ngay!"
            elif total_consumed <= 0:
                burn_rate = 0.0
                days_remaining = 999.0
                stockout_date_str = "Tồn kho ổn định"
                is_alert = bool(current_stock <= min_threshold)
                status_note = f"Cảnh báo: Tồn kho ({int(current_stock)}) dưới ngưỡng tối thiểu ({min_threshold})!" if is_alert else "Tồn kho chưa giảm"
            else:
                # Tốc độ tiêu thụ trung bình trong ngày đầu = số lượng đã tiêu hao hôm nay
                burn_rate = float(round(total_consumed, 2))
                days_remaining = float(round(current_stock / burn_rate, 2)) if burn_rate > 0 else 999.0
                
                projected_date = latest_timestamp + timedelta(days=days_remaining)
                stockout_date_str = projected_date.strftime("%d/%m/%Y %H:%M")

                # CẢNH BÁO KÍCH HOẠT KHI:
                # 1. Tồn kho đã giảm xuống dưới hoặc bằng ngưỡng tối thiểu (min_threshold)
                # 2. HOẶC Số ngày còn lại <= ngưỡng (ví dụ <= 3 ngày) VÀ tồn kho nằm trong vùng nguy hiểm
                is_below_min = current_stock <= min_threshold
                is_danger_stock = current_stock <= max(min_threshold * 2.0, burn_rate * self.alert_threshold_days)
                is_alert = bool(is_below_min or (days_remaining <= self.alert_threshold_days and is_danger_stock))
                
                if is_below_min and days_remaining > self.alert_threshold_days:
                    status_note = f"Cảnh báo: Tồn kho ({int(current_stock)}) dưới ngưỡng tối thiểu ({min_threshold})!"
                elif is_alert:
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
        # Chuẩn hóa theo ngày (Daily Resampling) + Hồi quy có trọng số thời gian (sample_weight)
        # + Fallback EMA khi người dùng nghỉ nhiều ngày không test làm R² giảm
        # ====================================================================
        reg_df = cleaned_df
        if total_time_span_days > 10.0:
            recent_cutoff = latest_timestamp - timedelta(days=7)
            recent_df = cleaned_df[cleaned_df['record_timestamp'] >= recent_cutoff].copy()
            if len(recent_df) >= 2:
                recent_span = (recent_df['record_timestamp'].iloc[-1] - recent_df['record_timestamp'].iloc[0]).total_seconds() / 86400.0
                if recent_span >= 1.0 and float(recent_df['stock_count'].iloc[0]) > current_stock:
                    r_start = recent_df['record_timestamp'].min()
                    recent_df['days_elapsed'] = (recent_df['record_timestamp'] - r_start).dt.total_seconds() / 86400.0
                    reg_df = recent_df.reset_index(drop=True)

        # Gom dữ liệu theo từng ngày có giao dịch (lấy tồn kho cuối ngày) để tránh cụm điểm cùng ngày kéo lệch hồi quy
        daily_series = (
            reg_df.set_index('record_timestamp')['stock_count']
            .resample('1D')
            .last()
            .dropna()
        )

        if len(daily_series) >= 2:
            day_start = daily_series.index.min()
            X = ((daily_series.index - day_start).total_seconds() / 86400.0).values.reshape(-1, 1)
            y = daily_series.values.astype(float)
            current_day_marker = float(X[-1][0])
        else:
            X = reg_df[['days_elapsed']].values
            y = reg_df['stock_count'].values.astype(float)
            current_day_marker = float(reg_df['days_elapsed'].iloc[-1])

        # Trọng số hàm mũ: ngày gần đây có trọng số cao hơn ngày cũ
        weights = np.exp(0.2 * np.arange(len(X), dtype=float))

        model = LinearRegression()
        model.fit(X, y, sample_weight=weights)

        slope = float(model.coef_[0])
        intercept = float(model.intercept_)

        y_pred = model.predict(X)
        r2 = float(r2_score(y, y_pred, sample_weight=weights)) if len(y) > 2 else 1.0

        # Tính EMA tốc độ tiêu thụ trên các ngày thực tế có giảm tồn (dự phòng khi nghỉ test nhiều ngày)
        daily_drops = np.maximum(0.0, -np.diff(y))
        active_drops = daily_drops[daily_drops > 0]
        ema_burn = float(pd.Series(active_drops).ewm(alpha=0.5).mean().iloc[-1]) if len(active_drops) > 0 else 0.0

        if current_stock <= 0:
            burn_rate = abs(slope) if slope < 0 else max(ema_burn, 1.0)
            days_remaining = 0.0
            stockout_date_str = "Đã hết hàng"
            is_alert = True
            status_note = "HẾT HÀNG - Cần nhập bổ sung ngay!"
        elif slope >= 0:
            if ema_burn > 0 and current_stock < float(y[0]):
                burn_rate = ema_burn
                days_remaining = max(0.0, current_stock / burn_rate)
                projected_date = latest_timestamp + timedelta(days=days_remaining)
                stockout_date_str = projected_date.strftime("%d/%m/%Y %H:%M")
                is_below_min = current_stock <= min_threshold
                is_danger_stock = current_stock <= max(min_threshold * 2.5, burn_rate * self.alert_threshold_days)
                is_alert = bool(is_below_min or (days_remaining <= self.alert_threshold_days and is_danger_stock))
                status_note = f"Dự báo theo EMA ({burn_rate:.1f} {unit}/ngày)"
            else:
                burn_rate = 0.0
                days_remaining = 999.0
                stockout_date_str = "Hàng đang tăng/ổn định"
                is_alert = bool(current_stock <= min_threshold)
                status_note = f"Cảnh báo: Tồn kho ({int(current_stock)}) dưới ngưỡng tối thiểu ({min_threshold})!" if is_alert else "Tồn kho an toàn, không có xu hướng giảm"
        else:
            raw_burn = abs(slope)
            # Nếu R² thấp (< 0.70) do nghỉ test nhiều ngày, kết hợp EMA các ngày có giao dịch để giữ dự báo ổn định
            if r2 < 0.70 and ema_burn > 0:
                burn_rate = 0.4 * raw_burn + 0.6 * ema_burn
            else:
                burn_rate = raw_burn

            t_zero = -intercept / slope
            days_by_line = max(0.0, t_zero - current_day_marker)
            days_by_stock = max(0.0, current_stock / burn_rate) if burn_rate > 0 else 999.0
            if r2 < 0.70 and ema_burn > 0:
                days_remaining = days_by_stock
            else:
                days_remaining = min(days_by_stock, days_by_line) if days_by_line > 0 else days_by_stock

            projected_date = latest_timestamp + timedelta(days=days_remaining)
            stockout_date_str = projected_date.strftime("%d/%m/%Y %H:%M")

            is_below_min = current_stock <= min_threshold
            is_danger_stock = current_stock <= max(min_threshold * 2.5, burn_rate * self.alert_threshold_days)
            is_alert = bool(is_below_min or (days_remaining <= self.alert_threshold_days and is_danger_stock))
            if is_below_min and days_remaining > self.alert_threshold_days:
                status_note = f"Cảnh báo: Tồn kho ({int(current_stock)}) dưới ngưỡng tối thiểu ({min_threshold})!"
            elif is_alert:
                status_note = f"Cảnh báo: Hết hàng sau ~{days_remaining:.1f} ngày"
            else:
                status_note = "Tồn kho bình thường"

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

    def analyze_top_selling_restock_advice(
        self,
        orders_df: pd.DataFrame,
        products_list: List[Dict[str, Any]],
        predictions_list: List[Dict[str, Any]] = None,
        lead_time_days: int = 3,
        target_cover_days: int = 14
    ) -> List[Dict[str, Any]]:
        """
        Phân tích các mặt hàng bán chạy nhất (Top Sellers) từ dữ liệu đơn hàng:
        - Xếp hạng theo tổng lượng bán & phân loại ABC (Pareto 80/20).
        - Phát hiện tăng tốc độ bán (7 ngày gần nhất so với nền trước đó).
        - Tính điểm đặt hàng lại ROP = (Burn Rate * Lead Time) + Safety Stock.
        - Đề xuất số lượng cần nhập trước để quản lý chủ động đặt hàng.
        """
        if not products_list:
            return []

        pred_map = {
            int(p["product_id"]): p
            for p in (predictions_list or [])
            if p.get("product_id") is not None
        }

        now = datetime.now()
        last_7d_cutoff = now - timedelta(days=7)

        stats_map: Dict[int, Dict[str, Any]] = {}
        if orders_df is not None and not orders_df.empty:
            odf = orders_df.copy()
            odf["created_at"] = pd.to_datetime(odf["created_at"], errors="coerce")
            odf["quantity"] = pd.to_numeric(odf["quantity"], errors="coerce").fillna(0)
            odf["total_price"] = pd.to_numeric(odf["total_price"], errors="coerce").fillna(0.0)
            odf = odf.dropna(subset=["created_at", "product_id"])

            for pid, grp in odf.groupby("product_id"):
                pid_int = int(pid)
                total_sold = int(grp["quantity"].sum())
                order_count = int(len(grp))
                total_revenue = float(grp["total_price"].sum())

                recent_grp = grp[grp["created_at"] >= last_7d_cutoff]
                prev_grp = grp[grp["created_at"] < last_7d_cutoff]
                sold_7d = int(recent_grp["quantity"].sum())
                sold_prev = int(prev_grp["quantity"].sum())

                first_order_dt = grp["created_at"].min()
                obs_days_7 = max(1.0, min(7.0, (now - first_order_dt).total_seconds() / 86400.0))
                avg_daily_7d = sold_7d / obs_days_7

                if sold_prev > 0:
                    prev_span_days = max(1.0, (last_7d_cutoff - first_order_dt).total_seconds() / 86400.0)
                    avg_daily_prev = sold_prev / prev_span_days
                    trend_pct = ((avg_daily_7d - avg_daily_prev) / avg_daily_prev) * 100.0 if avg_daily_prev > 0 else 0.0
                else:
                    trend_pct = 0.0

                stats_map[pid_int] = {
                    "total_sold": total_sold,
                    "order_count": order_count,
                    "total_revenue": total_revenue,
                    "sold_7d": sold_7d,
                    "avg_daily_7d": avg_daily_7d,
                    "trend_pct": round(max(-100.0, min(trend_pct, 500.0)), 1),
                }

        items: List[Dict[str, Any]] = []
        grand_total_sold = sum(s["total_sold"] for s in stats_map.values())

        for prod in products_list:
            pid = int(prod["id"])
            st = stats_map.get(pid, {
                "total_sold": 0,
                "order_count": 0,
                "total_revenue": 0.0,
                "sold_7d": 0,
                "avg_daily_7d": 0.0,
                "trend_pct": 0.0,
            })
            pred = pred_map.get(pid, {})
            current_stock = int(prod.get("current_stock") or 0)
            min_threshold = int(prod.get("min_threshold") or 10)
            reg_burn = float(pred.get("burn_rate") or 0.0)
            effective_burn = max(reg_burn, float(st["avg_daily_7d"]))

            items.append({
                "product_id": pid,
                "sku": str(prod.get("sku") or ""),
                "product_name": str(prod.get("product_name") or ""),
                "unit": str(prod.get("unit") or "Cái"),
                "current_stock": current_stock,
                "min_threshold": min_threshold,
                "total_sold": st["total_sold"],
                "order_count": st["order_count"],
                "total_revenue": round(st["total_revenue"], 0),
                "sold_7d": st["sold_7d"],
                "effective_burn_rate": round(effective_burn, 2),
                "trend_pct": st["trend_pct"],
            })

        # Sắp xếp từ bán chạy nhất -> ít nhất
        items.sort(key=lambda x: (x["total_sold"], x["order_count"], x["effective_burn_rate"]), reverse=True)

        cum_sold = 0
        for idx, item in enumerate(items, start=1):
            item["rank"] = idx
            sold = item["total_sold"]
            cum_sold += sold
            share_before = ((cum_sold - sold) / grand_total_sold) if grand_total_sold > 0 else 1.0

            if sold == 0:
                abc_class = "C"
            elif share_before < 0.80:
                abc_class = "A"
            elif share_before < 0.95:
                abc_class = "B"
            else:
                abc_class = "C"
            item["abc_class"] = abc_class

            burn = item["effective_burn_rate"]
            cur = item["current_stock"]
            min_th = item["min_threshold"]

            safety_stock = max(min_th, math.ceil(burn * 2)) if abc_class == "A" else min_th
            rop_stock = math.ceil(burn * lead_time_days) + safety_stock
            days_cover = (cur / burn) if burn > 0 else (0.0 if cur <= 0 else 999.0)

            should_restock_early = False
            reasons = []
            if cur <= 0 and sold > 0:
                should_restock_early = True
                reasons.append("Mặt hàng bán chạy đã hết tồn kho")
            elif cur <= rop_stock and sold > 0:
                should_restock_early = True
                reasons.append(f"Chạm điểm đặt hàng lại (ROP {rop_stock} {item['unit']})")
            elif abc_class == "A" and days_cover <= 7.0:
                should_restock_early = True
                reasons.append(f"Nhóm A bán chạy nhất, chỉ đủ bán ~{days_cover:.1f} ngày")
            elif item["trend_pct"] >= 30.0 and days_cover <= 10.0:
                should_restock_early = True
                reasons.append(f"Sức mua tăng +{item['trend_pct']:.0f}%")

            target_stock = max(rop_stock + min_th, math.ceil(burn * target_cover_days))
            recommended_qty = max(min_th * 2, target_stock - cur) if should_restock_early else 0

            item["rop_stock"] = int(rop_stock)
            item["days_of_cover"] = round(min(days_cover, 999.0), 1)
            item["should_restock_early"] = bool(should_restock_early)
            item["recommended_qty"] = int(recommended_qty)
            item["advice_reason"] = "; ".join(reasons) if reasons else "Tồn kho đủ đáp ứng nhu cầu"

        return items

ai_predictor = InventoryAIPredictor()
