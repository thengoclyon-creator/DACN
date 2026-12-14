# Smart Inventory AI

Ứng dụng web quản lý tồn kho, dùng hồi quy tuyến tính để dự báo thời điểm hết hàng và gửi cảnh báo sớm qua Telegram. Đồ án kết hợp phát triển web, xử lý dữ liệu/AI, REST API và các cơ chế giao tiếp mạng chịu lỗi.

## Mục tiêu và chức năng

- **Web Client:** xem sản phẩm và đặt hàng; đơn hàng cập nhật tồn kho.
- **Web Admin:** theo dõi sản phẩm, đơn hàng, lịch sử kho và kết quả dự báo.
- **AI dự báo:** tính tốc độ tiêu thụ (Burn Rate), ước tính số ngày còn hàng và đánh giá ngưỡng cảnh báo.
- **Telegram:** gửi cảnh báo qua HTTPS; người quản lý có thể xác nhận qua nút tương tác và Webhook.
- **Tự động hóa:** phân tích khi có CSV mới trong `data/incoming/` bằng Watchdog hoặc chạy theo lịch với Windows Task Scheduler.
- **Lưu trữ dự phòng:** MySQL là cơ sở dữ liệu chính; ứng dụng hỗ trợ SQLite khi MySQL không khả dụng.

## Kiến trúc

```mermaid
flowchart LR
    Customer[Khách hàng] -->|Web / Fetch API| Flask[Flask Web App & REST API]
    Admin[Quản trị viên] -->|Web Admin| Flask
    Flask -->|Đơn hàng, tồn kho| DB[(MySQL)]
    Flask -->|Dự phòng| SQLite[(SQLite)]
    CSV[CSV mới] --> Watcher[Watchdog]
    Watcher --> Pipeline[Pipeline phân tích]
    Flask --> Pipeline
    DB --> Pipeline
    SQLite --> Pipeline
    Pipeline --> Preprocess[Pandas: làm sạch & Burn Rate]
    Preprocess --> Model[Scikit-learn: Linear Regression]
    Model --> Decision{Đạt ngưỡng cảnh báo?}
    Decision -->|Có| Client[Telegram API Client]
    Client -->|HTTPS / JSON, retry & timeout| Telegram[Telegram Bot API]
    Telegram --> Manager[Điện thoại quản lý]
    Manager -->|Xác nhận| Webhook[Telegram Webhook]
    Webhook --> Flask
    Flask --> Logs[(Alert logs & system log)]
```

### Cơ sở lý thuyết

1. **Tiền xử lý chuỗi thời gian:** làm sạch bản ghi tồn kho, chuẩn hóa thời điểm quan sát thành số ngày và tính Burn Rate.
2. **Hồi quy tuyến tính:** mô hình hóa tồn kho theo thời gian `y = a·t + b`. Khi hệ số góc `a < 0`, nghiệm `t = -b/a` ước tính thời điểm tồn kho về 0; từ đó tính số ngày còn lại. Với chuỗi quan sát ngắn hơn một ngày, hệ thống xử lý riêng để tránh ngoại suy quá mức.
3. **Quyết định cảnh báo:** so sánh ngày còn hàng và mức tồn kho với ngưỡng cấu hình (`ALERT_THRESHOLD_DAYS`, mặc định 3 ngày).
4. **REST và giao tiếp mạng:** Flask cung cấp API JSON; Telegram Bot API nhận yêu cầu HTTPS. Client có timeout, retry/backoff và xử lý giới hạn tốc độ.
5. **Hướng sự kiện:** Watchdog phản ứng với CSV mới; Webhook nhận phản hồi xác nhận từ Telegram.

### Thành phần chính

| Thành phần | Vai trò |
|---|---|
| `web_app.py`, `templates/` | Flask app, giao diện khách hàng và quản trị |
| `core/database.py` | Truy cập MySQL và SQLite dự phòng |
| `core/ai_model.py` | Tiền xử lý và dự báo tồn kho |
| `core/pipeline.py` | Điều phối phân tích và gửi cảnh báo |
| `core/telegram_client.py` | Gọi Telegram Bot API, xử lý retry và timeout |
| `services/file_watcher.py` | Theo dõi thư mục nhận CSV |
| `services/webhook_server.py` | Endpoint nhận callback Telegram |
| `init_db.sql` | Tạo schema và dữ liệu mẫu |
| `sample_data/` | CSV mẫu cho chạy thử |
| `mo_hinh_kientruc_do_an.svg` | Sơ đồ kiến trúc dạng SVG |
| `BAO_CAO_GIAI_THICH_KIEN_TRUC_DO_AN.md` | Báo cáo giải thích kiến trúc và nguyên lý |

## Cài đặt và chạy

Yêu cầu: Python 3.10 trở lên và pip. MySQL là tùy chọn nếu muốn dùng cơ sở dữ liệu chính.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Điền thông tin Telegram và cơ sở dữ liệu cần thiết trong `.env`. Không commit file `.env` hoặc bất kỳ token/mật khẩu nào.

```powershell
python main.py --web
```

- Web Client: <http://localhost:5000/>
- Web Admin: <http://localhost:5000/admin>
- Sơ đồ: <http://localhost:5000/diagram>
- Tài liệu: <http://localhost:5000/document>

Một số lệnh khác:

```powershell
python main.py --run-once
python main.py --watch
python main.py --test-db
python main.py --test-telegram
python scripts/test_web_endpoints.py
python scripts/test_all_features.py
```

## Quy ước nhánh Git

| Nhánh | Mục đích |
|---|---|
| `main` | Bản dự phòng/ổn định; không làm việc trực tiếp trên nhánh này |
| `develop` | Nhánh phát triển và tích hợp chính; Pull Request đã duyệt được đưa vào đây |
| `backend` | Nhánh làm việc cho API, database, AI và dịch vụ |
| `frontend` | Nhánh làm việc cho giao diện và trải nghiệm người dùng |

**Mọi thay đổi phải được push lên nhánh làm việc (`backend` hoặc `frontend`) rồi tạo Pull Request vào `develop`. Không push trực tiếp lên `develop` hoặc `main`.** Chỉ cập nhật `main` từ `develop` khi có mốc ổn định/release.

### Bắt đầu làm việc

Lần đầu lấy mã nguồn:

```powershell
git clone https://github.com/thengoclyon-creator/DACN.git
cd DACN
git switch develop
git pull origin develop
```

Chọn nhánh theo phần việc:

```powershell
git switch backend
git pull origin backend
```

Hoặc nếu làm giao diện:

```powershell
git switch frontend
git pull origin frontend
```

### Commit, push và tạo Pull Request

Trước khi làm, đồng bộ nhánh đang phụ trách với `develop` để nhận thay đổi mới. Ví dụ làm backend:

```powershell
git switch backend
git pull origin backend
git fetch origin
git merge origin/develop
```

Sau khi chỉnh sửa và chạy kiểm tra phù hợp:

```powershell
git add .
git commit -m "Mô tả ngắn gọn thay đổi"
git push -u origin backend
```

Vào GitHub, tạo **Pull Request** với:

- **Base:** `develop`
- **Compare:** `backend` (hoặc `frontend`)

Chờ review và kiểm tra CI trước khi merge. Sau khi PR được merge, đồng bộ nhánh làm việc:

```powershell
git switch backend
git fetch origin
git merge origin/develop
git push origin backend
```

Đối với `frontend`, thay `backend` bằng `frontend` trong các lệnh tương ứng. Nếu có xung đột, giải quyết trên nhánh làm việc, kiểm tra lại rồi push cập nhật lên chính nhánh đó; PR vẫn hướng vào `develop`.

### Sơ đồ luồng Git

```text
backend  ── Pull Request ──┐
                           ├──> develop ── mốc ổn định/release ──> main
frontend ── Pull Request ──┘
```

Nên bật bảo vệ nhánh trên GitHub: yêu cầu Pull Request và review cho `develop`, cấm force-push/xóa `develop` và `main`; đặt `develop` làm default branch của repository.

## An toàn thông tin

- `.env`, database cục bộ, log, môi trường ảo và dữ liệu đầu vào riêng không thuộc Git.
- Chỉ đưa cấu hình mẫu không chứa bí mật vào `.env.example`.
- Nếu token đã từng được commit hoặc chia sẻ, hãy thu hồi/đổi token tại nhà cung cấp trước khi dùng lại.
