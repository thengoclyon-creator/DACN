"""
core/email_client.py: Module gửi email OTP thật qua Gmail SMTP (STARTTLS / SSL)
Sử dụng thư viện chuẩn smtplib và email.mime của Python, không cần cài gói ngoài.
"""

import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from typing import Tuple
from dotenv import dotenv_values

from config import BASE_DIR
from core.logger import logger


def mask_email(email: str) -> str:
    """Che bớt phần tên email để bảo mật khi hiển thị lên giao diện."""
    email = (email or "").strip()
    if "@" not in email:
        return email
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*" * max(len(local) - 1, 1)
    else:
        masked_local = local[:2] + "*" * min(len(local) - 2, 6)
    return f"{masked_local}@{domain}"


def _load_smtp_settings() -> dict:
    """Đọc lại cấu hình SMTP từ .env (ưu tiên .env mới nhất, fallback os.environ)."""
    env_file = BASE_DIR / ".env"
    file_vals = dotenv_values(env_file) if env_file.exists() else {}

    def _get(key: str, default: str = "") -> str:
        val = file_vals.get(key)
        if val is None or str(val).strip() == "":
            val = os.getenv(key, default)
        return str(val or default).strip()

    host = _get("SMTP_HOST", "smtp.gmail.com")
    try:
        port = int(_get("SMTP_PORT", "587"))
    except ValueError:
        port = 587
    username = _get("SMTP_USERNAME", "")
    # Google App Password thường có dạng "xxxx xxxx xxxx xxxx" -> bỏ khoảng trắng
    password = _get("SMTP_PASSWORD", "").replace(" ", "")
    from_name = _get("SMTP_FROM_NAME", "SmartStore")
    try:
        timeout = float(_get("SMTP_TIMEOUT_SECONDS", "15"))
    except ValueError:
        timeout = 15.0

    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "from_name": from_name,
        "timeout": timeout,
    }


def send_otp_email(to_email: str, username: str, otp_code: str, purpose: str = "reset", expires_minutes: int = 15) -> Tuple[bool, str]:
    """
    Gửi email chứa mã OTP 6 chữ số tới Gmail người dùng qua SMTP.
    purpose: "register" (xác thực đăng ký) hoặc "reset" (khôi phục mật khẩu).
    Trả về (True, message) nếu gửi thành công, (False, error_message) nếu lỗi.
    """
    recipient = (to_email or "").strip()
    if not recipient or "@" not in recipient:
        return False, "Tài khoản chưa có địa chỉ Gmail/Email hợp lệ để nhận OTP."

    cfg = _load_smtp_settings()
    if not cfg["username"] or not cfg["password"]:
        logger.warning("[Gmail SMTP] Chưa cấu hình SMTP_USERNAME hoặc SMTP_PASSWORD trong file .env.")
        return (
            False,
            "Máy chủ chưa cấu hình Gmail gửi thư (hãy điền SMTP_USERNAME và Mật khẩu ứng dụng SMTP_PASSWORD của cửa hàng trong file .env)."
        )

    is_register = purpose == "register"
    title_label = "Xác thực đăng ký tài khoản" if is_register else "Khôi phục mật khẩu"
    action_desc = (
        "xác thực địa chỉ Gmail khi đăng ký tài khoản mới"
        if is_register
        else "đặt lại mật khẩu tài khoản"
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[SmartStore] Mã OTP {title_label.lower()}: {otp_code}"
    msg["From"] = formataddr((cfg["from_name"], cfg["username"]))
    msg["To"] = recipient

    text_body = (
        f"Xin chào {username},\n\n"
        f"Bạn vừa yêu cầu mã OTP để {action_desc} trên SmartStore.\n"
        f"Mã OTP xác nhận của bạn là: {otp_code}\n"
        f"Mã này có hiệu lực trong {expires_minutes} phút.\n\n"
        f"Nếu bạn không yêu cầu thao tác này, vui lòng bỏ qua email.\n"
        f"Trân trọng,\nSmartStore"
    )

    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto; border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden;">
        <div style="background: #1e3a8a; color: #ffffff; padding: 18px 24px;">
            <h2 style="margin: 0; font-size: 18px;">SmartStore - {title_label}</h2>
        </div>
        <div style="padding: 24px; color: #1e293b; line-height: 1.6;">
            <p style="margin-top: 0;">Xin chào <strong>{username}</strong>,</p>
            <p>Bạn vừa yêu cầu mã xác thực OTP để {action_desc} trên SmartStore.</p>
            <div style="background: #f1f5f9; border: 1px dashed #2563eb; border-radius: 10px; padding: 16px; text-align: center; margin: 20px 0;">
                <div style="font-size: 12px; color: #64748b; text-transform: uppercase; letter-spacing: 1px;">Mã OTP của bạn</div>
                <div style="font-size: 32px; font-weight: 800; letter-spacing: 6px; color: #2563eb; margin-top: 6px;">{otp_code}</div>
            </div>
            <p style="font-size: 13px; color: #475569;">Mã có hiệu lực trong <strong>{expires_minutes} phút</strong>. Không chia sẻ mã này cho bất kỳ ai.</p>
            <p style="font-size: 12px; color: #94a3b8; margin-bottom: 0;">Nếu bạn không thực hiện yêu cầu này, hãy bỏ qua email này.</p>
        </div>
    </div>
    """

    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    context = ssl.create_default_context()
    try:
        if cfg["port"] == 465:
            with smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=cfg["timeout"], context=context) as server:
                server.login(cfg["username"], cfg["password"])
                server.sendmail(cfg["username"], [recipient], msg.as_string())
        else:
            with smtplib.SMTP(cfg["host"], cfg["port"], timeout=cfg["timeout"]) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                server.login(cfg["username"], cfg["password"])
                server.sendmail(cfg["username"], [recipient], msg.as_string())

        logger.info(f"[Gmail SMTP] Đã gửi OTP khôi phục mật khẩu tới '{recipient}' (user={username}).")
        return True, f"Đã gửi mã OTP tới {mask_email(recipient)}"

    except smtplib.SMTPAuthenticationError as auth_err:
        logger.error(f"[Gmail SMTP] Lỗi xác thực tài khoản gửi email: {auth_err}")
        return (
            False,
            "Đăng nhập Gmail SMTP thất bại! Hãy kiểm tra lại SMTP_USERNAME và sử dụng Mật khẩu ứng dụng (App Password 16 ký tự) của Google trong file .env."
        )
    except Exception as exc:
        logger.error(f"[Gmail SMTP] Lỗi gửi email tới '{recipient}': {exc}")
        return False, f"Không thể gửi email OTP qua Gmail SMTP: {exc}"
