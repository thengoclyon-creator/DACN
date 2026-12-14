@echo off
chcp 65001 > nul
echo ====================================================================
echo  KHỞI CHẠY HỆ THỐNG MÁY CHỦ WEB (CLIENT MUA HÀNG + SERVER KIỂM KÊ)
echo ====================================================================
echo.
echo  👉 Web Client (Khách mua hàng):   http://localhost:5000/
echo  👉 Web Server (Quản trị kiểm kê): http://localhost:5000/admin
echo.
echo ====================================================================

:: Di chuyển đến thư mục gốc của đồ án
cd /d "%~dp0\.."

:: Kích hoạt môi trường ảo Python
call .\venv\Scripts\activate.bat

:: Khởi chạy máy chủ Web
python main.py --web

