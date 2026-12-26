"""
scripts/generate_product_images.py: Tạo bộ ảnh sản phẩm vector chất lượng cao
lưu tại static/images/products/ để hiển thị đẹp mắt trên Web Client & Admin.
"""

from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "static" / "images" / "products"
OUT_DIR.mkdir(parents=True, exist_ok=True)

IMAGES = {
    "gao-st25.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef3c7"/><stop offset="100%" stop-color="#fde68a"/></linearGradient>
    <linearGradient id="bag" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#f3f4f6"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="260" rx="95" ry="16" fill="#d97706" opacity="0.2"/>
  <path d="M125 60 Q200 45 275 60 L290 235 Q200 255 110 235 Z" fill="url(#bag)" stroke="#b45309" stroke-width="4"/>
  <path d="M135 55 L265 55 L258 75 L142 75 Z" fill="#b45309"/>
  <rect x="130" y="95" width="140" height="105" rx="12" fill="#15803d"/>
  <text x="200" y="135" font-family="Segoe UI, Arial" font-size="26" font-weight="900" fill="#fde047" text-anchor="middle">GẠO ST25</text>
  <text x="200" y="162" font-family="Segoe UI, Arial" font-size="15" font-weight="700" fill="#ffffff" text-anchor="middle">ÔNG CUA - ĐẶC SẢN</text>
  <rect x="165" y="175" width="70" height="20" rx="10" fill="#fde047"/>
  <text x="200" y="189" font-family="Segoe UI, Arial" font-size="12" font-weight="800" fill="#14532d" text-anchor="middle">TÚI 5 KG</text>
  <circle cx="265" cy="88" r="20" fill="#dc2626"/>
  <text x="265" y="93" font-family="Segoe UI, Arial" font-size="11" font-weight="800" fill="#fff" text-anchor="middle">TOP 1</text>
</svg>''',

    "khau-trang-n95.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#e0f2fe"/><stop offset="100%" stop-color="#bae6fd"/></linearGradient>
    <linearGradient id="box" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0284c7"/><stop offset="100%" stop-color="#0369a1"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="255" rx="115" ry="15" fill="#0369a1" opacity="0.2"/>
  <rect x="90" y="70" width="220" height="165" rx="14" fill="url(#box)" stroke="#075985" stroke-width="3"/>
  <rect x="108" y="88" width="184" height="72" rx="10" fill="#ffffff"/>
  <path d="M165 110 C185 95 215 95 235 110 L242 135 C215 148 185 148 158 135 Z" fill="#e0f2fe" stroke="#0284c7" stroke-width="3"/>
  <path d="M158 118 Q140 122 158 130 M242 118 Q260 122 242 130" fill="none" stroke="#0284c7" stroke-width="2.5"/>
  <text x="200" y="190" font-family="Segoe UI, Arial" font-size="24" font-weight="900" fill="#ffffff" text-anchor="middle">KHẨU TRANG N95</text>
  <text x="200" y="214" font-family="Segoe UI, Arial" font-size="13" font-weight="600" fill="#bae6fd" text-anchor="middle">KHÁNG KHUẨN Y TẾ 5 LỚP</text>
  <circle cx="290" cy="82" r="18" fill="#16a34a"/>
  <path d="M282 82 L288 88 L298 76" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round"/>
</svg>''',

    "sua-tuoi.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#eff6ff"/><stop offset="100%" stop-color="#dbeafe"/></linearGradient>
    <linearGradient id="carton" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#e0f2fe"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="260" rx="75" ry="14" fill="#1d4ed8" opacity="0.2"/>
  <polygon points="150,70 250,70 235,45 165,45" fill="#1d4ed8"/>
  <rect x="150" y="70" width="100" height="175" rx="6" fill="url(#carton)" stroke="#1e40af" stroke-width="3"/>
  <rect x="150" y="105" width="100" height="80" fill="#2563eb"/>
  <text x="200" y="138" font-family="Segoe UI, Arial" font-size="18" font-weight="900" fill="#ffffff" text-anchor="middle">VINAMILK</text>
  <text x="200" y="160" font-family="Segoe UI, Arial" font-size="14" font-weight="700" fill="#fde047" text-anchor="middle">SỮA TƯƠI 100%</text>
  <text x="200" y="220" font-family="Segoe UI, Arial" font-size="22" font-weight="900" fill="#1e3a8a" text-anchor="middle">1 LÍT</text>
  <circle cx="200" cy="58" r="7" fill="#ffffff"/>
</svg>''',

    "ca-phe.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef2f2"/><stop offset="100%" stop-color="#fed7aa"/></linearGradient>
    <linearGradient id="pouch" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#78350f"/><stop offset="100%" stop-color="#451a03"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="258" rx="85" ry="14" fill="#451a03" opacity="0.25"/>
  <rect x="130" y="55" width="140" height="190" rx="14" fill="url(#pouch)" stroke="#290f02" stroke-width="3"/>
  <rect x="145" y="95" width="110" height="100" rx="10" fill="#fef3c7"/>
  <path d="M180 128 C180 112 220 112 220 128 C220 144 180 144 180 128 Z" fill="#451a03"/>
  <path d="M188 128 Q200 120 212 128" fill="none" stroke="#fef3c7" stroke-width="2.5"/>
  <text x="200" y="164" font-family="Segoe UI, Arial" font-size="16" font-weight="900" fill="#451a03" text-anchor="middle">ROBUSTA</text>
  <text x="200" y="182" font-family="Segoe UI, Arial" font-size="11" font-weight="700" fill="#92400e" text-anchor="middle">ĐẮK LẮK NGUYÊN CHẤT</text>
</svg>''',

    "coca.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fee2e2"/><stop offset="100%" stop-color="#fecaca"/></linearGradient>
    <linearGradient id="can" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#dc2626"/><stop offset="50%" stop-color="#ef4444"/><stop offset="100%" stop-color="#991b1b"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="255" rx="65" ry="13" fill="#991b1b" opacity="0.25"/>
  <rect x="148" y="58" width="104" height="186" rx="16" fill="url(#can)" stroke="#7f1d1d" stroke-width="3"/>
  <rect x="155" y="52" width="90" height="12" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/>
  <rect x="155" y="238" width="90" height="10" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/>
  <path d="M148 165 Q200 135 252 155" fill="none" stroke="#ffffff" stroke-width="6" opacity="0.9"/>
  <text x="200" y="135" font-family="Georgia, serif" font-style="italic" font-size="25" font-weight="900" fill="#ffffff" text-anchor="middle">Coca-Cola</text>
  <text x="200" y="205" font-family="Segoe UI, Arial" font-size="13" font-weight="700" fill="#fecaca" text-anchor="middle">ORIGINAL 350ML</text>
</svg>''',

    "pepsi.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#dbeafe"/><stop offset="100%" stop-color="#bfdbfe"/></linearGradient>
    <linearGradient id="can" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#1d4ed8"/><stop offset="50%" stop-color="#2563eb"/><stop offset="100%" stop-color="#1e3a8a"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="255" rx="65" ry="13" fill="#1e3a8a" opacity="0.25"/>
  <rect x="148" y="58" width="104" height="186" rx="16" fill="url(#can)" stroke="#1e3a8a" stroke-width="3"/>
  <rect x="155" y="52" width="90" height="12" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/>
  <rect x="155" y="238" width="90" height="10" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/>
  <circle cx="200" cy="130" r="32" fill="#ffffff"/>
  <path d="M170 124 A32 32 0 0 1 230 124 Q200 135 170 124 Z" fill="#ef4444"/>
  <path d="M170 138 A32 32 0 0 0 230 138 Q200 129 170 138 Z" fill="#1d4ed8"/>
  <text x="200" y="195" font-family="Segoe UI, Arial" font-size="22" font-weight="900" fill="#ffffff" text-anchor="middle">PEPSI</text>
  <text x="200" y="215" font-family="Segoe UI, Arial" font-size="12" font-weight="700" fill="#bfdbfe" text-anchor="middle">500ML</text>
</svg>''',

    "redbull.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef9c3"/><stop offset="100%" stop-color="#dbeafe"/></linearGradient>
    <linearGradient id="can" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#1e40af"/><stop offset="50%" stop-color="#e2e8f0"/><stop offset="100%" stop-color="#1e3a8a"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="255" rx="58" ry="12" fill="#1e3a8a" opacity="0.2"/>
  <rect x="155" y="54" width="90" height="190" rx="14" fill="url(#can)" stroke="#1e3a8a" stroke-width="3"/>
  <rect x="160" y="48" width="80" height="11" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/>
  <circle cx="200" cy="138" r="24" fill="#facc15"/>
  <text x="200" y="102" font-family="Segoe UI, Arial" font-size="18" font-weight="900" fill="#dc2626" text-anchor="middle">Red Bull</text>
  <text x="200" y="145" font-family="Segoe UI, Arial" font-size="14" font-weight="900" fill="#dc2626" text-anchor="middle">⚡</text>
  <text x="200" y="200" font-family="Segoe UI, Arial" font-size="12" font-weight="800" fill="#0f172a" text-anchor="middle">ENERGY 250ML</text>
</svg>''',

    "sprite.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#dcfce7"/><stop offset="100%" stop-color="#bbf7d0"/></linearGradient>
    <linearGradient id="can" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#15803d"/><stop offset="50%" stop-color="#22c55e"/><stop offset="100%" stop-color="#166534"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="255" rx="65" ry="13" fill="#166534" opacity="0.25"/>
  <rect x="148" y="58" width="104" height="186" rx="16" fill="url(#can)" stroke="#14532d" stroke-width="3"/>
  <rect x="155" y="52" width="90" height="12" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/>
  <rect x="155" y="238" width="90" height="10" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/>
  <circle cx="200" cy="135" r="34" fill="#fde047" opacity="0.95"/>
  <text x="200" y="143" font-family="Segoe UI, Arial" font-size="23" font-weight="900" fill="#14532d" text-anchor="middle">Sprite</text>
  <text x="200" y="205" font-family="Segoe UI, Arial" font-size="12" font-weight="700" fill="#dcfce7" text-anchor="middle">LEMON-LIME 500ML</text>
</svg>''',

    "mi-hao-hao.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#ffe4e6"/><stop offset="100%" stop-color="#fecdd3"/></linearGradient>
    <linearGradient id="box" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#e11d48"/><stop offset="100%" stop-color="#be123c"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="256" rx="125" ry="15" fill="#be123c" opacity="0.22"/>
  <rect x="75" y="64" width="250" height="178" rx="12" fill="url(#box)" stroke="#9f1239" stroke-width="3"/>
  <rect x="75" y="102" width="250" height="72" fill="#f43f5e" opacity="0.5"/>
  <ellipse cx="200" cy="128" rx="68" ry="30" fill="#fde047" stroke="#b45309" stroke-width="2.5"/>
  <text x="200" y="136" font-family="Segoe UI, Arial" font-size="24" font-weight="900" fill="#be123c" text-anchor="middle">HẢO HẢO</text>
  <text x="200" y="192" font-family="Segoe UI, Arial" font-size="16" font-weight="800" fill="#ffffff" text-anchor="middle">MÌ TÔM CHUA CAY</text>
  <rect x="140" y="206" width="120" height="22" rx="11" fill="#fde047"/>
  <text x="200" y="221" font-family="Segoe UI, Arial" font-size="12" font-weight="900" fill="#881337" text-anchor="middle">THÙNG 30 GÓI</text>
</svg>''',

    "aquafina.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#e0f2fe"/><stop offset="100%" stop-color="#bae6fd"/></linearGradient>
    <linearGradient id="bottle" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#f0f9ff"/><stop offset="50%" stop-color="#ffffff"/><stop offset="100%" stop-color="#bae6fd"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <ellipse cx="200" cy="258" rx="70" ry="13" fill="#0369a1" opacity="0.22"/>
  <rect x="182" y="38" width="36" height="18" rx="4" fill="#0284c7"/>
  <path d="M184 56 L216 56 L236 92 L236 238 Q200 250 164 238 L164 92 Z" fill="url(#bottle)" stroke="#0284c7" stroke-width="3"/>
  <rect x="164" y="114" width="72" height="62" fill="#0284c7"/>
  <path d="M164 134 Q182 122 200 134 T236 134" fill="none" stroke="#bae6fd" stroke-width="2.5"/>
  <text x="200" y="156" font-family="Segoe UI, Arial" font-size="14" font-weight="900" fill="#ffffff" text-anchor="middle">AQUAFINA</text>
  <text x="200" y="206" font-family="Segoe UI, Arial" font-size="11" font-weight="800" fill="#0369a1" text-anchor="middle">NƯỚC TINH KHIẾT</text>
  <rect x="145" y="220" width="110" height="20" rx="10" fill="#0369a1"/>
  <text x="200" y="234" font-family="Segoe UI, Arial" font-size="11" font-weight="800" fill="#ffffff" text-anchor="middle">THÙNG 24 CHAI</text>
</svg>''',

    "default-product.svg": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#f1f5f9"/><stop offset="100%" stop-color="#e2e8f0"/></linearGradient>
  </defs>
  <rect width="400" height="300" fill="url(#bg)"/>
  <rect x="135" y="85" width="130" height="120" rx="16" fill="#3b82f6" stroke="#1d4ed8" stroke-width="3"/>
  <path d="M135 120 L265 120 M200 85 L200 205" stroke="#bfdbfe" stroke-width="4"/>
  <text x="200" y="242" font-family="Segoe UI, Arial" font-size="14" font-weight="700" fill="#475569" text-anchor="middle">SẢN PHẨM SMARTSTORE</text>
</svg>'''
}

for fname, svg in IMAGES.items():
    (OUT_DIR / fname).write_text(svg, encoding="utf-8")

print(f"[OK] Đã tạo {len(IMAGES)} ảnh sản phẩm tại: {OUT_DIR}")
