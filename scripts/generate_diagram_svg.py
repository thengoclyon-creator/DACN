"""
scripts/generate_diagram_svg.py: Vẽ lại sơ đồ kiến trúc hệ thống KHÔNG BỊ CHÈN CHỮ
1. Tách các khối có khoảng cách rộng rãi (Canvas 1200 x 1180px)
2. Mọi đoạn văn bản dài đều được xuống dòng (2-3 dòng ngắn gọn, kích thước chuẩn 11-13px)
3. Các đường kẻ (arrows) đi theo rãnh riêng (dedicated channels), tuyệt đối KHÔNG cắt ngang qua chữ
4. Mọi nhãn dán trên đường kẻ đều có nền trắng (white badge) với viền bo tròn để không bao giờ bị đè chữ
"""

svg_content = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 1180" width="100%" height="100%" style="background:#ffffff; font-family:'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;">
  <defs>
    <!-- Mũi tên xám đậm nét -->
    <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
      <polygon points="0 0, 8 4, 0 8" fill="#1e293b" />
    </marker>
    <!-- Mũi tên xanh cho luồng kích hoạt AI & Cảnh báo -->
    <marker id="arrow-blue" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
      <polygon points="0 0, 8 4, 0 8" fill="#2563eb" />
    </marker>
    <!-- Mũi tên đỏ cho Push Notification chuông báo -->
    <marker id="arrow-red" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
      <polygon points="0 0, 8 4, 0 8" fill="#dc2626" />
    </marker>
    <!-- Mũi tên xanh lá cho luồng Webhook Callback phản hồi -->
    <marker id="arrow-green" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
      <polygon points="0 0, 8 4, 0 8" fill="#16a34a" />
    </marker>
  </defs>

  <!-- ==================================================================== -->
  <!-- 0. TIÊU ĐỀ TỔNG THỂ CỦA SƠ ĐỒ                                        -->
  <!-- ==================================================================== -->
  <text x="600" y="38" font-size="19" font-weight="800" fill="#0f172a" text-anchor="middle" letter-spacing="0.5">SƠ ĐỒ KIẾN TRÚC VẬN HÀNH HỆ THỐNG ĐỒ ÁN</text>
  <text x="600" y="60" font-size="12.5" font-weight="600" fill="#475569" text-anchor="middle">Đề tài: Ứng Dụng AI Dự Đoán Dữ Liệu &amp; Cảnh Báo Sớm Tự Động Qua API</text>

  <!-- ==================================================================== -->
  <!-- 1. KHỐI TRÁI: MÁY CHỦ NỘI BỘ (FLASK APPLICATION, AI & DATABASE)      -->
  <!-- ==================================================================== -->
  <rect x="35" y="80" width="540" height="1060" fill="#ffffff" stroke="#1e293b" stroke-width="1.8" rx="6"/>
  <rect x="35" y="80" width="540" height="38" fill="#f8fafc" stroke="#1e293b" stroke-width="1.8" rx="6"/>
  <text x="305" y="104" font-size="13.5" font-weight="800" fill="#0f172a" text-anchor="middle" letter-spacing="0.3">PHÂN VÙNG 1: MÁY CHỦ NỘI BỘ (FLASK &amp; AI ENGINE)</text>

  <!-- 1.1 Tầng Giao Diện Web -->
  <rect x="55" y="135" width="500" height="120" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2" rx="5"/>
  <text x="305" y="155" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">1. Tầng Giao Diện Người Dùng (Web Frontend - Port 5000)</text>

  <!-- Sub-card: Web Client -->
  <rect x="75" y="165" width="220" height="75" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(185, 175)">
    <path d="M-14,-3 L-9,-3 L-4,9 L11,9 L14,-1 L-7,-1" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <circle cx="-2" cy="13" r="2" fill="#0f172a"/>
    <circle cx="9" cy="13" r="2" fill="#0f172a"/>
    <text x="0" y="27" font-size="12" font-weight="700" fill="#0f172a" text-anchor="middle">Web Client (Khách Hàng)</text>
    <text x="0" y="42" font-size="10.5" fill="#475569" text-anchor="middle">Xem danh mục &amp; Đặt mua hàng</text>
  </g>

  <!-- Sub-card: Web Admin -->
  <rect x="315" y="165" width="220" height="75" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(425, 175)">
    <rect x="-14" y="-5" width="28" height="18" rx="2" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <line x1="-8" y1="5" x2="-8" y2="1" stroke="#0f172a" stroke-width="1.8"/>
    <line x1="-2" y1="5" x2="-2" y2="-2" stroke="#0f172a" stroke-width="1.8"/>
    <line x1="4" y1="5" x2="4" y2="3" stroke="#0f172a" stroke-width="1.8"/>
    <text x="0" y="27" font-size="12" font-weight="700" fill="#0f172a" text-anchor="middle">Web Server Admin</text>
    <text x="0" y="42" font-size="10.5" fill="#475569" text-anchor="middle">Kiểm kê tồn &amp; Thêm mặt hàng</text>
  </g>


  <!-- 1.2 Tầng Tiếp Nhận & Tự Động Hóa -->
  <rect x="55" y="275" width="500" height="120" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2" rx="5"/>
  <text x="305" y="295" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">2. Tiếp Nhận Sự Kiện &amp; Tự Động Hóa (Controllers)</text>

  <!-- Sub-card: Flask REST API Gateway -->
  <rect x="75" y="305" width="220" height="75" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(185, 315)">
    <rect x="-14" y="-4" width="28" height="20" rx="2" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <line x1="-9" y1="1" x2="3" y2="1" stroke="#0f172a" stroke-width="1.4"/>
    <line x1="-9" y1="6" x2="9" y2="6" stroke="#0f172a" stroke-width="1.4"/>
    <circle cx="7" cy="1" r="2" fill="#16a34a"/>
    <text x="0" y="27" font-size="12" font-weight="700" fill="#0f172a" text-anchor="middle">Flask REST API Gateway</text>
    <text x="0" y="42" font-size="10.5" fill="#475569" text-anchor="middle">Xử lý POST /api/order</text>
  </g>

  <!-- Sub-card: Watchdog File Monitor -->
  <rect x="315" y="305" width="220" height="75" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(425, 315)">
    <path d="M-15,4 C-9,-3 9,-3 15,4 C9,11 -9,11 -15,4 Z" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <circle cx="0" cy="4" r="3.5" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <circle cx="0" cy="4" r="1.5" fill="#0f172a"/>
    <text x="0" y="27" font-size="12" font-weight="700" fill="#0f172a" text-anchor="middle">Watchdog Service (Polling)</text>
    <text x="0" y="42" font-size="10.5" fill="#475569" text-anchor="middle">Tự kích hoạt khi có CSV mới</text>
  </g>


  <!-- 1.3 Tầng Xử Lý Trí Tuệ Nhân Tạo (Data & AI Engine) -->
  <rect x="55" y="415" width="500" height="385" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2" rx="5"/>
  <text x="305" y="435" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">3. Xử Lý Dữ Liệu &amp; Trí Tuệ Nhân Tạo (Data &amp; AI Engine)</text>

  <!-- Sub-card AI 1: Pandas Preprocessing -->
  <rect x="75" y="445" width="460" height="95" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(305, 455)">
    <circle cx="0" cy="7" r="10" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <path d="M0,-5 L0,19 M-12,7 L12,7" stroke="#0f172a" stroke-width="1.4"/>
    <circle cx="0" cy="7" r="5" fill="#ffffff" stroke="#0f172a" stroke-width="1.2"/>
    <text x="0" y="30" font-size="12.5" font-weight="700" fill="#0f172a" text-anchor="middle">Tiền Xử Lý Dữ Liệu (Pandas)</text>
    <text x="0" y="46" font-size="11" fill="#475569" text-anchor="middle">• Làm sạch dữ liệu nhiễu, chuẩn hóa mốc timestamp theo ngày</text>
    <text x="0" y="61" font-size="11" font-weight="600" fill="#2563eb" text-anchor="middle">• Tính Tốc độ tiêu thụ trung bình (Burn Rate = Hàng bán / Ngày)</text>
  </g>

  <!-- Mũi tên dọc trong AI 1 -> 2 -->
  <line x1="305" y1="540" x2="305" y2="560" stroke="#1e293b" stroke-width="1.5" stroke-dasharray="3,3" marker-end="url(#arrow)"/>

  <!-- Sub-card AI 2: Scikit-Learn Regression -->
  <rect x="75" y="565" width="460" height="110" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(305, 575)">
    <line x1="-12" y1="12" x2="12" y2="12" stroke="#0f172a" stroke-width="1.6"/>
    <line x1="-12" y1="12" x2="-12" y2="-6" stroke="#0f172a" stroke-width="1.6"/>
    <line x1="-10" y1="-2" x2="10" y2="10" stroke="#dc2626" stroke-width="2"/>
    <circle cx="10" cy="10" r="2.5" fill="#dc2626"/>
    <text x="0" y="30" font-size="12.5" font-weight="700" fill="#0f172a" text-anchor="middle">Mô Hình Học Máy Dự Báo (Scikit-Learn)</text>
    <text x="0" y="46" font-size="11" fill="#475569" text-anchor="middle">• Hồi quy tuyến tính (Linear Regression): Tồn kho = a * time + b</text>
    <text x="0" y="62" font-size="11.5" font-weight="700" fill="#dc2626" text-anchor="middle">• Tìm giao điểm Count = 0 =&gt; Dự đoán: "Còn X ngày nữa sẽ hết hàng"</text>
  </g>

  <!-- Mũi tên dọc trong AI 2 -> 3 -->
  <line x1="305" y1="675" x2="305" y2="695" stroke="#1e293b" stroke-width="1.5" stroke-dasharray="3,3" marker-end="url(#arrow)"/>

  <!-- Sub-card AI 3: Alert Filter -->
  <rect x="75" y="700" width="460" height="85" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(305, 710)">
    <path d="M-8,-4 L0,-11 L8,-4 L8,6 C8,10 0,13 0,13 C0,13 -8,10 -8,6 Z" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <path d="M-3,2 L-1,4 L4,-1" fill="none" stroke="#16a34a" stroke-width="1.6"/>
    <text x="0" y="27" font-size="12" font-weight="700" fill="#0f172a" text-anchor="middle">Bộ Lọc Đánh Giá Ngưỡng Nguy Cấp</text>
    <text x="0" y="43" font-size="11" fill="#475569" text-anchor="middle">• Điều kiện kích hoạt: Số ngày còn lại &lt;= 3 ngày</text>
    <text x="0" y="58" font-size="11" fill="#475569" text-anchor="middle">• Kiểm tra ngưỡng an toàn thực tế để tránh báo động giả</text>
  </g>


  <!-- 1.4 Tầng Lưu Trữ & Ghi Log Quản Trị -->
  <rect x="55" y="820" width="500" height="195" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2" rx="5"/>
  <text x="305" y="840" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">4. Lưu Trữ Dữ Liệu &amp; Ghi Log Quản Trị (Storage &amp; Logging)</text>

  <!-- Sub-card: MySQL Database -->
  <rect x="75" y="855" width="220" height="145" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(185, 870)">
    <ellipse cx="0" cy="-6" rx="18" ry="5" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <path d="M-18,-6 L-18,6 C-18,9 18,9 18,6 L18,-6" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <path d="M-18,6 L-18,18 C-18,21 18,21 18,18 L18,6" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <text x="0" y="34" font-size="12" font-weight="700" fill="#0f172a" text-anchor="middle">MySQL Database</text>
    <text x="0" y="49" font-size="10.5" font-weight="600" fill="#2563eb" text-anchor="middle">(XAMPP Port 3307)</text>
    <text x="0" y="64" font-size="10" fill="#475569" text-anchor="middle">• Bảng products (danh mục)</text>
    <text x="0" y="77" font-size="10" fill="#475569" text-anchor="middle">• Bảng orders (đơn mua)</text>
    <text x="0" y="90" font-size="10" fill="#475569" text-anchor="middle">• Bảng stock_history (tồn kho)</text>
    <text x="0" y="103" font-size="10" fill="#475569" text-anchor="middle">• Bảng alert_logs (cảnh báo)</text>
  </g>

  <!-- Sub-card: System Logging -->
  <rect x="315" y="855" width="220" height="145" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(425, 870)">
    <rect x="-14" y="-8" width="28" height="32" rx="2" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <line x1="-8" y1="-1" x2="8" y2="-1" stroke="#0f172a" stroke-width="1.4"/>
    <line x1="-8" y1="5" x2="8" y2="5" stroke="#0f172a" stroke-width="1.4"/>
    <line x1="-8" y1="11" x2="2" y2="11" stroke="#0f172a" stroke-width="1.4"/>
    <text x="0" y="34" font-size="12" font-weight="700" fill="#0f172a" text-anchor="middle">Ghi Log Hệ Thống</text>
    <text x="0" y="49" font-size="10.5" font-weight="600" fill="#0f172a" text-anchor="middle">logs/system.log</text>
    <text x="0" y="64" font-size="10" fill="#475569" text-anchor="middle">• Ghi mã HTTP (200, 429, 500)</text>
    <text x="0" y="77" font-size="10" fill="#475569" text-anchor="middle">• Ghi độ trễ Round-trip time</text>
    <text x="0" y="90" font-size="10" fill="#475569" text-anchor="middle">• Ghi vết rớt mạng &amp; Retry</text>
    <text x="0" y="103" font-size="10" fill="#475569" text-anchor="middle">• Phục vụ quản trị &amp; bảo trì</text>
  </g>


  <!-- ==================================================================== -->
  <!-- 2. KHỐI PHẢI: GIAO THỨC MẠNG, API & CẢNH BÁO TELEGRAM BOT            -->
  <!-- ==================================================================== -->
  <rect x="625" y="80" width="540" height="1060" fill="#ffffff" stroke="#1e293b" stroke-width="1.8" rx="6"/>
  <rect x="625" y="80" width="540" height="38" fill="#f8fafc" stroke="#1e293b" stroke-width="1.8" rx="6"/>
  <text x="895" y="104" font-size="13.5" font-weight="800" fill="#0f172a" text-anchor="middle" letter-spacing="0.3">PHÂN VÙNG 2: GIAO THỨC MẠNG, API &amp; CẢNH BÁO CLOUD</text>

  <!-- 2.1 Khối Chịu Lỗi Mạng & HTTP Client -->
  <rect x="645" y="135" width="500" height="325" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2" rx="5"/>
  <text x="895" y="155" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">1. Giao Thức Mạng &amp; Cơ Chế Chịu Lỗi (Network Resilience)</text>

  <!-- Sub-card: RESTful API Client -->
  <rect x="665" y="165" width="460" height="85" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(895, 175)">
    <rect x="-15" y="-5" width="30" height="20" rx="2" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <line x1="-15" y1="-5" x2="0" y2="5" stroke="#0f172a" stroke-width="1.3"/>
    <line x1="15" y1="-5" x2="0" y2="5" stroke="#0f172a" stroke-width="1.3"/>
    <circle cx="10" cy="8" r="2.5" fill="#16a34a"/>
    <text x="0" y="27" font-size="12.5" font-weight="700" fill="#0f172a" text-anchor="middle">RESTful API Client (Thư viện requests)</text>
    <text x="0" y="43" font-size="11" fill="#475569" text-anchor="middle">• Đóng gói dữ liệu cảnh báo thành chuẩn JSON</text>
    <text x="0" y="58" font-size="11" fill="#475569" text-anchor="middle">• Thiết lập Header và gửi POST qua kênh mã hóa HTTPS / TLS 1.3</text>
  </g>

  <!-- Mũi tên dọc trong mạng 1 -> 2 -->
  <line x1="895" y1="250" x2="895" y2="265" stroke="#1e293b" stroke-width="1.5" stroke-dasharray="3,3" marker-end="url(#arrow)"/>

  <!-- Sub-card: Exponential Backoff & Jitter -->
  <rect x="665" y="270" width="460" height="95" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(895, 280)">
    <circle cx="0" cy="5" r="11" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <line x1="0" y1="5" x2="0" y2="-1" stroke="#0f172a" stroke-width="1.6"/>
    <line x1="0" y1="5" x2="5" y2="8" stroke="#0f172a" stroke-width="1.6"/>
    <text x="0" y="28" font-size="12.5" font-weight="700" fill="#0f172a" text-anchor="middle">Cơ Chế Chịu Lỗi Mạng (Network Resilience)</text>
    <text x="0" y="44" font-size="11" fill="#475569" text-anchor="middle">• Thuật toán Exponential Backoff: Tự động chờ 1s, 2s, 4s, 8s khi rớt mạng</text>
    <text x="0" y="59" font-size="11" font-weight="600" fill="#2563eb" text-anchor="middle">• Random Jitter (+-0.5s): Chống nghẽn mạng &amp; tránh làm sập ứng dụng</text>
  </g>

  <!-- Mũi tên dọc trong mạng 2 -> 3 -->
  <line x1="895" y1="365" x2="895" y2="380" stroke="#1e293b" stroke-width="1.5" stroke-dasharray="3,3" marker-end="url(#arrow)"/>

  <!-- Sub-card: Rate Limit & Timeout -->
  <rect x="665" y="385" width="460" height="65" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(895, 395)">
    <text x="0" y="16" font-size="12" font-weight="700" fill="#0f172a" text-anchor="middle">Xử Lý Giới Hạn Tốc Độ (Rate Limit) &amp; Timeout</text>
    <text x="0" y="32" font-size="11" fill="#475569" text-anchor="middle">• Đọc mã HTTP 429 &amp; trích xuất header Retry-After để tự chờ</text>
    <text x="0" y="46" font-size="11" fill="#475569" text-anchor="middle">• Thiết lập Timeout (3s kết nối / 10s đọc dữ liệu) ngăn treo tiến trình</text>
  </g>


  <!-- 2.2 Hạ Tầng Đám Mây Telegram Bot API -->
  <rect x="645" y="480" width="500" height="230" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2" rx="5"/>
  <text x="895" y="500" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">2. Hạ Tầng Đám Mây Telegram Bot API</text>

  <!-- Sub-card: Telegram Cloud -->
  <rect x="665" y="510" width="460" height="90" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(895, 520)">
    <path d="M-15,-3 L15,-10 L5,12 L0,2 L-8,5 Z" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <path d="M0,2 L15,-10" stroke="#0f172a" stroke-width="1.3"/>
    <text x="0" y="28" font-size="12.5" font-weight="700" fill="#0f172a" text-anchor="middle">Telegram Cloud Server Gateway</text>
    <text x="0" y="44" font-size="11" fill="#475569" text-anchor="middle">• Định danh Bot đích danh: @my_project_NA_bot</text>
    <text x="0" y="59" font-size="11" font-weight="600" fill="#0284c7" text-anchor="middle">• Định tuyến mạng tới Chat ID Quản lý: YOUR_TELEGRAM_CHAT_ID_HERE</text>
  </g>

  <!-- Mũi tên dọc trong Telegram 1 -> 2 -->
  <line x1="895" y1="600" x2="895" y2="615" stroke="#1e293b" stroke-width="1.5" stroke-dasharray="3,3" marker-end="url(#arrow)"/>

  <!-- Sub-card: Push Notification -->
  <rect x="665" y="620" width="460" height="80" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(895, 630)">
    <path d="M-7,3 L7,3 C7,3 9,1 9,-4 C9,-9 5,-12 0,-12 C-5,-12 -9,-9 -9,-4 C-9,1 -7,3 -7,3 Z" fill="none" stroke="#dc2626" stroke-width="1.6"/>
    <path d="M-3,5 C-3,7 3,7 3,5" fill="none" stroke="#dc2626" stroke-width="1.6"/>
    <text x="0" y="25" font-size="12" font-weight="700" fill="#dc2626" text-anchor="middle">Phát Chuông Cảnh Báo Khẩn (Push Notification)</text>
    <text x="0" y="41" font-size="11" fill="#475569" text-anchor="middle">• Gửi nội dung: Tên hàng, Lượng tồn kho, Số ngày dự kiến hết hàng</text>
    <text x="0" y="55" font-size="11" fill="#475569" text-anchor="middle">• Đính kèm nút bấm phản hồi tương tác (Inline Keyboard Markup)</text>
  </g>


  <!-- 2.3 Thiết Bị Nhận & Webhook Phản Hồi Hai Chiều -->
  <rect x="645" y="730" width="500" height="285" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2" rx="5"/>
  <text x="895" y="750" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">3. Thiết Bị Nhận &amp; Tương Tác Hai Chiều (Webhook Callback)</text>

  <!-- Sub-card: Manager Smartphone -->
  <rect x="665" y="760" width="460" height="95" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(895, 770)">
    <rect x="-13" y="-6" width="26" height="38" rx="3" fill="none" stroke="#0f172a" stroke-width="1.6"/>
    <rect x="-10" y="-2" width="20" height="27" rx="1.5" fill="none" stroke="#64748b" stroke-width="1"/>
    <circle cx="0" cy="28" r="1.5" fill="#0f172a"/>
    <text x="0" y="44" font-size="12.5" font-weight="700" fill="#0f172a" text-anchor="middle">Điện Thoại Người Quản Lý (Telegram Client)</text>
    <text x="0" y="60" font-size="11" fill="#475569" text-anchor="middle">• Nhận tin nhắn thông báo tức thời kèm chuông báo động</text>
    <text x="0" y="74" font-size="11" fill="#475569" text-anchor="middle">• Xem chi tiết phân tích AI và số ngày hàng sắp cạn</text>
  </g>

  <!-- Mũi tên dọc trong Thiết bị 1 -> 2 -->
  <line x1="895" y1="855" x2="895" y2="870" stroke="#1e293b" stroke-width="1.5" stroke-dasharray="3,3" marker-end="url(#arrow)"/>

  <!-- Sub-card: Interactive Callback Button -->
  <rect x="665" y="875" width="460" height="125" fill="#ffffff" stroke="#94a3b8" stroke-width="1.2" rx="4"/>
  <g transform="translate(895, 885)">
    <!-- Nút bấm giả lập xanh lá -->
    <rect x="-70" y="0" width="140" height="26" rx="13" fill="#16a34a"/>
    <text x="0" y="17" font-size="11.5" font-weight="700" fill="#ffffff" text-anchor="middle">✔ ĐÃ XEM CẢNH BÁO</text>
    <text x="0" y="44" font-size="12.5" font-weight="700" fill="#0f172a" text-anchor="middle">Phản Hồi Hai Chiều Qua Webhook (Two-Way Communication)</text>
    <text x="0" y="60" font-size="11" fill="#475569" text-anchor="middle">• Người quản lý chạm vào nút "Đã xem cảnh báo" ngay trên điện thoại</text>
    <text x="0" y="75" font-size="11" fill="#475569" text-anchor="middle">• Telegram Bot API bắn tín hiệu POST Webhook ngược về máy chủ Flask</text>
    <text x="0" y="90" font-size="11" font-weight="600" fill="#16a34a" text-anchor="middle">• Tự động cập nhật trạng thái "ĐÃ XÁC NHẬN" vào Cơ sở dữ liệu</text>
  </g>


  <!-- ==================================================================== -->
  <!-- 3. CÁC ĐƯỜNG KẺ LIÊN KẾT LUỒNG VẬN HÀNH (ĐI THEO RÃNH, KHÔNG ĐÈ CHỮ) -->
  <!-- ==================================================================== -->

  <!-- LUỒNG 1A: Web Client đặt mua hàng -> Flask API Gateway -->
  <path d="M185,240 L185,305" fill="none" stroke="#1e293b" stroke-width="1.6" stroke-dasharray="4,4" marker-end="url(#arrow)"/>
  <g transform="translate(185, 272)">
    <rect x="-42" y="-10" width="84" height="20" rx="3" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>
    <text x="0" y="4" font-size="10" font-weight="600" fill="#0f172a" text-anchor="middle">1. Đặt mua hàng</text>
  </g>

  <!-- LUỒNG 1B: Web Admin kiểm kê/thêm hàng -> Flask API Gateway -->
  <path d="M425,240 L425,270 L250,270 L250,305" fill="none" stroke="#1e293b" stroke-width="1.5" stroke-dasharray="4,4" marker-end="url(#arrow)"/>
  <g transform="translate(340, 270)">
    <rect x="-42" y="-9" width="84" height="18" rx="3" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>
    <text x="0" y="4" font-size="9.5" font-weight="600" fill="#0f172a" text-anchor="middle">Nhập kiểm kê</text>
  </g>

  <!-- LUỒNG 2: Flask API Gateway cập nhật đơn hàng & Trừ tồn kho -> MySQL Database -->
  <!-- Đi men theo rãnh ngoài bên trái (x = 45), KHÔNG CẮT NGANG CHỮ NÀO -->
  <path d="M75,345 L45,345 L45,900 L75,900" fill="none" stroke="#1e293b" stroke-width="1.6" stroke-dasharray="4,4" marker-end="url(#arrow)"/>
  <g transform="translate(45, 620)">
    <rect x="-11" y="-55" width="22" height="110" rx="3" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>
    <text x="0" y="0" font-size="9.5" font-weight="700" fill="#0f172a" transform="rotate(-90, 0, 0)" text-anchor="middle">2. Ghi đơn hàng &amp; Trừ tồn kho</text>
  </g>

  <!-- LUỒNG 3A: Flask API Gateway kích hoạt tiến trình AI -->
  <path d="M185,380 L185,415 L260,415 L260,445" fill="none" stroke="#2563eb" stroke-width="1.6" stroke-dasharray="4,4" marker-end="url(#arrow-blue)"/>
  <g transform="translate(225, 415)">
    <rect x="-48" y="-9" width="96" height="18" rx="3" fill="#ffffff" stroke="#bfdbfe" stroke-width="1"/>
    <text x="0" y="4" font-size="9.5" font-weight="700" fill="#2563eb" text-anchor="middle">3. Kích hoạt AI</text>
  </g>

  <!-- LUỒNG 3B: Watchdog phát hiện CSV mới cũng kích hoạt AI -->
  <path d="M425,380 L425,415 L350,415 L350,445" fill="none" stroke="#2563eb" stroke-width="1.5" stroke-dasharray="4,4" marker-end="url(#arrow-blue)"/>

  <!-- LUỒNG 4: AI truy vấn lịch sử tồn kho từ MySQL Database -->
  <!-- Đi từ MySQL Database (185, 855) ngược lên Pandas (185, 540) theo rãnh sạch -->
  <path d="M150,855 L150,550 L185,550 L185,540" fill="none" stroke="#1e293b" stroke-width="1.4" stroke-dasharray="3,3" marker-end="url(#arrow)"/>
  <g transform="translate(150, 710)">
    <rect x="-10" y="-45" width="20" height="90" rx="3" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>
    <text x="0" y="0" font-size="9" font-weight="600" fill="#475569" transform="rotate(-90, 0, 0)" text-anchor="middle">Đọc dữ liệu lịch sử</text>
  </g>

  <!-- LUỒNG 5: AI kích hoạt CẢNH BÁO KHẨN CẤP sang Phân Vùng Mạng (Requests Client) -->
  <!-- Đi ra khỏi rãnh giữa (x = 600), chạy lên tầng mạng (y = 205) rồi vào Requests Client -->
  <path d="M535,742 L600,742 L600,205 L665,205" fill="none" stroke="#2563eb" stroke-width="2" stroke-dasharray="4,4" marker-end="url(#arrow-blue)"/>
  <g transform="translate(600, 470)">
    <rect x="-12" y="-95" width="24" height="190" rx="4" fill="#ffffff" stroke="#2563eb" stroke-width="1.5"/>
    <text x="0" y="0" font-size="10.5" font-weight="800" fill="#2563eb" transform="rotate(-90, 0, 0)" text-anchor="middle">4. KÍCH HOẠT CẢNH BÁO KHẨN (&lt;= 3 NGÀY)</text>
  </g>

  <!-- LUỒNG 6: Từ Tầng Mạng gọi sang Máy Chủ Telegram Cloud -->
  <path d="M895,450 L895,510" fill="none" stroke="#1e293b" stroke-width="1.8" stroke-dasharray="4,4" marker-end="url(#arrow)"/>
  <g transform="translate(895, 480)">
    <rect x="-55" y="-10" width="110" height="20" rx="3" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>
    <text x="0" y="4" font-size="10" font-weight="700" fill="#0f172a" text-anchor="middle">5. Gửi POST HTTPS</text>
  </g>

  <!-- LUỒNG 7: Telegram Cloud gửi Push Notification reo chuông tới Điện Thoại Quản Lý -->
  <path d="M895,700 L895,760" fill="none" stroke="#dc2626" stroke-width="2" stroke-dasharray="4,4" marker-end="url(#arrow-red)"/>
  <g transform="translate(895, 730)">
    <rect x="-65" y="-10" width="130" height="20" rx="3" fill="#ffffff" stroke="#fca5a5" stroke-width="1.2"/>
    <text x="0" y="4" font-size="10.5" font-weight="800" fill="#dc2626" text-anchor="middle">6. PUSH NOTIFICATION</text>
  </g>

  <!-- LUỒNG 8: Người quản lý bấm nút "Đã xem" -> Webhook Callback gửi ngược về Flask Webhook & MySQL -->
  <!-- Đi ngang qua rãnh đáy (y = 1015), đi thẳng vào MySQL Database & Ghi Log -->
  <path d="M665,940 L600,940 L600,1015 L305,1015 L305,1000" fill="none" stroke="#16a34a" stroke-width="2" stroke-dasharray="4,4" marker-end="url(#arrow-green)"/>
  <g transform="translate(480, 1015)">
    <rect x="-115" y="-11" width="230" height="22" rx="3" fill="#ffffff" stroke="#86efac" stroke-width="1.4"/>
    <text x="0" y="5" font-size="10.5" font-weight="800" fill="#16a34a" text-anchor="middle">7. WEBHOOK CALLBACK: XÁC NHẬN "ĐÃ XEM"</text>
  </g>

</svg>
'''

with open("c:/DA WEB/DACN/mo_hinh_kientruc_do_an.svg", "w", encoding="utf-8") as f:
    f.write(svg_content)

print("[OK] Đã tạo thành công c:/DA WEB/DACN/mo_hinh_kientruc_do_an.svg KHÔNG BỊ CHÈN CHỮ!")
