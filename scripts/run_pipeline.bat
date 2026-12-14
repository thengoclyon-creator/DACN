@echo off
chcp 65001 > nul
echo ====================================================================
echo  KHỞI CHẠY HỆ THỐNG AI DỰ ĐOÁN & CẢNH BÁO TỒN KHO TỰ ĐỘNG
echo ====================================================================

:: Di chuyển đến thư mục gốc của đồ án
cd /d "%~dp0\.."

:: Kích hoạt môi trường ảo Python
call .\venv\Scripts\activate.bat

:: Chạy pipeline phân tích AI và phát cảnh báo
python main.py --run-once

echo ====================================================================
echo  TIẾN TRÌNH HOÀN TẤT - KIỂM TRA FILE LOGS/SYSTEM.LOG ĐỂ BIẾT CHI TIẾT
echo ====================================================================

