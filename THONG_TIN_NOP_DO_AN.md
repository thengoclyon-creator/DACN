# THÔNG TIN NỘP SẢN PHẨM ĐỒ ÁN
## Ứng dụng AI dự đoán dữ liệu và cảnh báo sớm tự động qua API

---

## 1. Nội dung và ý tưởng

Các cửa hàng và kho hàng vừa và nhỏ thường chỉ phát hiện hết hàng khi kệ đã trống. Lúc đó họ đã mất doanh thu và mất khách. Kiểm kê thủ công thì tốn thời gian và hay bị chậm.

**Ý tưởng:** Xây dựng một hệ thống tự theo dõi tồn kho. AI học từ lịch sử bán hàng để dự đoán chính xác **"Còn X ngày nữa sẽ hết hàng"**. Khi nguy cơ hết hàng nằm trong 3 ngày tới, hệ thống **tự gửi cảnh báo qua Telegram Bot API** đến điện thoại người quản lý. Người quản lý có thể bấm nút xác nhận ngay trên tin nhắn, và tín hiệu được gửi ngược về máy chủ qua Webhook.

Hệ thống gồm:
- **Web Client:** khách xem sản phẩm và đặt mua hàng.
- **Web Admin:** quản lý xem đơn hàng, kiểm kê kho, thêm sản phẩm và xem bảng dự báo AI.
- **AI Engine + Network Client:** chạy ngầm để phân tích dữ liệu và gửi cảnh báo.

---

## 2. Cơ sở lý thuyết và công nghệ sử dụng

### Cơ sở lý thuyết
- **Tiền xử lý dữ liệu chuỗi thời gian:** làm sạch dữ liệu, chuẩn hóa timestamp về đơn vị ngày, tính tốc độ tiêu thụ (Burn Rate).
- **Hồi quy tuyến tính (Linear Regression):** mô hình hóa tồn kho theo công thức `y = a·t + b`, rồi giải `y = 0` để có `t = -b/a`, tức thời điểm hết hàng. Dùng hệ số R² để đánh giá độ tin cậy.
- **Giao thức HTTP/HTTPS, RESTful API, JSON, TLS.**
- **Network Resilience:** Exponential Backoff + Jitter, Timeout, xử lý Rate Limit (HTTP 429).
- **Kiến trúc hướng sự kiện (Event-driven):** dùng Watchdog và Webhook.

### Công nghệ
| Nhóm | Công nghệ |
|---|---|
| Ngôn ngữ | Python 3.13 |
| Xử lý dữ liệu & AI | pandas, numpy, scikit-learn |
| Mạng & API | requests (HTTPS/TLS), Telegram Bot API, Flask Webhook |
| Web | Flask, HTML5, CSS3, JavaScript (Fetch API), Bootstrap 5 |
| Cơ sở dữ liệu | MySQL (XAMPP, cổng 3307), SQLite dự phòng |
| Tự động hóa | watchdog, Windows Task Scheduler |
| Giám sát | Python logging (RotatingFileHandler → system.log) |

---

## 3. Chức năng chính của sản phẩm

1. **Bán hàng online (Web Client):** xem sản phẩm, tìm kiếm, đặt mua. Tồn kho được trừ ngay theo thời gian thực.
2. **Quản trị kho (Web Admin):** xem các thẻ KPI, đơn hàng mới, kiểm kê hoặc nhập thêm hàng, thêm mặt hàng mới.
3. **AI dự báo hết hàng:** tính Burn Rate, chạy hồi quy tuyến tính, dự đoán số ngày còn lại và ngày hết hàng, kèm độ tin cậy R².
4. **Bộ lọc cảnh báo kép:** chỉ báo động khi số ngày còn lại ≤ 3 **và** tồn kho đã thực sự thấp. Điều này giúp tránh cảnh báo giả.
5. **Cảnh báo tự động qua Telegram:** gửi qua HTTPS, kèm nút bấm tương tác (Inline Keyboard).
6. **Webhook hai chiều:** quản lý bấm "Đã xem" trên Telegram, máy chủ nhận tín hiệu và cập nhật trạng thái ACK vào cơ sở dữ liệu.
7. **Chống lỗi mạng:** tự retry theo Exponential Backoff + Jitter, tự chờ khi gặp HTTP 429, có Timeout 3s/10s.
8. **Tự động hóa:** Watchdog tự chạy AI khi có file CSV mới. Task Scheduler quét định kỳ lúc 8h sáng.
9. **Ghi log hệ thống:** lưu HTTP status code, độ trễ (ms) và lỗi mạng vào `logs/system.log`.

---

## 4. Tính sáng tạo và khả năng ứng dụng, thương mại hóa

### Tính sáng tạo
- Kết hợp **AI dự báo** với **kỹ thuật mạng chịu lỗi** trong cùng một hệ thống khép kín: dữ liệu → dự báo → cảnh báo → phản hồi.
- **Chuẩn hóa thời gian quan sát:** sửa lỗi ngoại suy khi dữ liệu mới có trong vài phút. Ví dụ, trước khi sửa, mua 5/100 lon thì hệ thống báo "0.02 ngày"; sau khi sửa thì báo đúng là "19 ngày".
- Cảnh báo **có tương tác** qua Webhook, không chỉ là thông báo một chiều.
- Hệ thống **không bị gián đoạn** khi rớt mạng hoặc MySQL mất kết nối, vì có retry và SQLite dự phòng.

### Khả năng ứng dụng
Có thể dùng cho tạp hóa, minimart, nhà thuốc, quán cà phê, kho linh kiện, bếp nhà hàng, kho vật tư y tế, trường học...

### Thương mại hóa
- Bán dạng **SaaS thu phí theo tháng** cho cửa hàng nhỏ, chia gói theo số mặt hàng hoặc chi nhánh.
- Làm **plugin tích hợp** cho các phần mềm bán hàng (POS) như KiotViet, Sapo, Haravan.
- Chi phí vận hành thấp: Telegram miễn phí, mô hình nhẹ, không cần GPU.

---

## 5. Hướng phát triển trong tương lai

1. Nâng cấp mô hình dự báo: **ARIMA, Prophet, LSTM**, có tính đến yếu tố mùa vụ, ngày lễ và khuyến mãi.
2. **Tự động tạo đơn đặt hàng** gửi nhà cung cấp khi sắp hết hàng.
3. Thêm kênh cảnh báo: **Zalo OA, Email, SMS**.
4. Triển khai lên **Cloud** (Docker, VPS, HTTPS domain), hỗ trợ nhiều chi nhánh.
5. Bổ sung **xác thực**: đăng nhập admin, JWT, kiểm tra secret token của Webhook.
6. Làm **ứng dụng di động** và dashboard biểu đồ trực quan.
7. Kết nối **IoT**: cân điện tử, RFID, cảm biến kệ hàng để cập nhật tồn kho tự động.

---

## 6. Hình ảnh / Ảnh chụp màn hình sản phẩm (cần chụp)

| # | Màn hình | Đường dẫn |
|---|---|---|
| 1 | Sơ đồ kiến trúc hệ thống | http://localhost:5000/diagram (bấm "Tải hình PNG") |
| 2 | Web Client – danh sách sản phẩm | http://localhost:5000/ |
| 3 | Web Client – hộp thoại đặt hàng | http://localhost:5000/ → "Mua ngay" |
| 4 | Web Admin – bảng dự báo AI | http://localhost:5000/admin |
| 5 | Web Admin – thêm sản phẩm / kiểm kê | http://localhost:5000/admin |
| 6 | Tin nhắn cảnh báo Telegram có nút bấm | Điện thoại (Telegram) |
| 7 | Cơ sở dữ liệu MySQL (4 bảng) | phpMyAdmin / HeidiSQL |
| 8 | File log hệ thống | logs/system.log |

---

## 7. Liên kết Video Demo (tùy chọn, tối đa 5 link HTTPS)

Gợi ý quay 1 video 2–3 phút theo kịch bản: mua hàng → AI dự báo → Telegram reo → bấm xác nhận Webhook. Sau đó tải lên YouTube (chế độ *Không công khai*) hoặc Google Drive (*Bất kỳ ai có link*).

1. https://youtu.be/________  (Demo tổng thể hệ thống)
2. https://youtu.be/________  (Demo cảnh báo Telegram + Webhook)
3. https://drive.google.com/________  (Mã nguồn / báo cáo)
