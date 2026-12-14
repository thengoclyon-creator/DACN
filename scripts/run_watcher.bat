@echo off
chcp 65001 > nul
echo ====================================================================
echo  KHỞI CHẠY TIẾN TRÌNH GIÁM SÁT THƯ MỤC NGẦM (EVENT-DRIVEN WATCHDOG)
echo ====================================================================

:: Di chuyển đến thư mục gốc của đồ án
cd /d "%~dp0\.."

:: Kích hoạt môi trường ảo Python
call .\venv\Scripts\activate.bat

:: Chạy dịch vụ Watchdog
python main.py --watch

