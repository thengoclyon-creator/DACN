"""
services/file_watcher.py: Phân hệ Tự động hóa hướng sự kiện (Event-Driven Architecture)
Sử dụng thư viện Watchdog để theo dõi thư mục máy chủ và tự động kích hoạt AI
ngay khi có file dữ liệu tồn kho mới được đẩy vào.
"""

import time
import os
from pathlib import Path
import pandas as pd
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileModifiedEvent
from config import INCOMING_DATA_DIR
from core.logger import logger
from core.pipeline import pipeline

class NewDataFileHandler(FileSystemEventHandler):
    """Bắt các sự kiện tạo mới hoặc sửa đổi file trong thư mục giám sát"""

    def __init__(self):
        super().__init__()
        self.processed_files = set()

    def process_file(self, file_path_str: str):
        path = Path(file_path_str)
        # Chỉ xử lý các file CSV hợp lệ và bỏ qua file tạm
        if not path.is_file() or path.suffix.lower() not in ['.csv', '.txt']:
            return

        if path.name.startswith("~") or path.name.startswith("."):
            return

        file_id = f"{path.name}_{path.stat().st_mtime}"
        if file_id in self.processed_files:
            return

        logger.info(f"[Watchdog Event] Phát hiện file dữ liệu mới: {path.name}")
        
        # Chờ 0.5s để đảm bảo tiến trình ghi file bên ngoài đã hoàn tất
        time.sleep(0.5)

        try:
            logger.info(f"Đang tiến hành đọc và tiền xử lý dữ liệu từ: {path.resolve()}")
            df_new = pd.read_csv(path)
            
            # Kích hoạt pipeline dự đoán và cảnh báo tự động
            result = pipeline.run(custom_df=df_new)
            
            logger.info(
                f"[Tự động hóa hoàn tất] File: {path.name} | "
                f"Sản phẩm: {result.get('total_products')} | "
                f"Cảnh báo phát đi: {result.get('alerts_sent')}"
            )
            self.processed_files.add(file_id)

        except Exception as e:
            logger.error(f"[Lỗi xử lý file tự động] Không thể đọc hoặc phân tích file {path.name}: {e}")

    def on_created(self, event):
        if not event.is_directory:
            self.process_file(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self.process_file(event.src_path)

def start_watcher_service():
    """Khởi động tiến trình chạy ngầm giám sát thư mục"""
    INCOMING_DATA_DIR.mkdir(parents=True, exist_ok=True)
    event_handler = NewDataFileHandler()
    observer = Observer()
    observer.schedule(event_handler, path=str(INCOMING_DATA_DIR), recursive=False)
    
    observer.start()
    logger.info(f"[*] Dịch vụ Watchdog đã kích hoạt. Đang theo dõi thư mục: {INCOMING_DATA_DIR.resolve()}")
    logger.info("(*) Bất kỳ file CSV mới nào được kéo thả vào đây sẽ tự động kích hoạt mô hình AI và cảnh báo!")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Đang dừng dịch vụ Watchdog...")
        observer.stop()
    observer.join()

if __name__ == "__main__":
    start_watcher_service()

