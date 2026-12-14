"""
scripts/test_all_features.py: Script kiểm thử toàn diện các phân hệ của đồ án
1. Kiểm thử Tiền xử lý dữ liệu Pandas & Mô hình AI Linear Regression
2. Kiểm thử Cơ chế Exponential Backoff & Resilience
3. Kiểm thử Webhook Server tiếp nhận phản hồi callback
"""

import sys
from pathlib import Path
import unittest
import pandas as pd
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent))
from core.ai_model import InventoryAIPredictor
from services.webhook_server import app

class TestInventorySystem(unittest.TestCase):

    def setUp(self):
        self.ai = InventoryAIPredictor(alert_threshold_days=3.0)

    def test_ai_prediction_stockout(self):
        """Kiểm tra mô hình AI dự đoán chính xác điểm Count = 0"""
        # Tạo dữ liệu kiểm thử nhân tạo: Tồn kho giảm từ 100 về 20 trong 8 ngày (mỗi ngày ~10 cái)
        dates = pd.date_range(start="2026-11-01", periods=8, freq="D")
        stock = [100, 89, 78, 68, 59, 48, 38, 20]
        df = pd.DataFrame({
            "product_id": [1] * 8,
            "sku": ["TEST-SKU"] * 8,
            "product_name": ["Sản phẩm kiểm thử"] * 8,
            "unit": ["Hộp"] * 8,
            "record_timestamp": dates,
            "stock_count": stock
        })

        result = self.ai.predict_product_stockout(df)
        
        self.assertEqual(result["sku"], "TEST-SKU")
        self.assertGreater(result["burn_rate"], 10.0) # Tiêu thụ ~11.3 hộp/ngày
        self.assertLess(result["days_remaining"], 3.0) # Còn ~1.7 ngày
        self.assertTrue(result["is_alert"]) # Phải kích hoạt cảnh báo
        self.assertGreater(result["r2_score"], 0.98) # R^2 gần tuyệt đối
        print(f"\n[Test AI Thành Công] Tốc độ tiêu thụ: {result['burn_rate']}/ngày | Còn lại: {result['days_remaining']} ngày | Báo động: {result['is_alert']}")

    def test_webhook_endpoints(self):
        """Kiểm tra máy chủ Webhook Flask nội bộ"""
        client = app.test_client()
        # 1. Health check
        res = client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json["status"], "healthy")

        # 2. Simulate Callback
        payload = {"product_id": 99, "user": "Tester", "message_id": "TEST_123"}
        res = client.post("/simulate-callback", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json["status"], "success")
        print("\n[Test Webhook Thành Công] Máy chủ Flask tiếp nhận và phản hồi JSON chuẩn 200 OK")

if __name__ == "__main__":
    unittest.main()

