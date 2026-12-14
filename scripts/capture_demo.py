import os
import time
from playwright.sync_api import sync_playwright

os.makedirs("c:/DA WEB/DACN/demo_media", exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        record_video_dir="c:/DA WEB/DACN/demo_media",
        record_video_size={"width": 1280, "height": 800}
    )
    page = context.new_page()

    # 1. Web Client
    page.goto("http://localhost:5000/", wait_until="networkidle")
    time.sleep(1.5)
    page.screenshot(path="c:/DA WEB/DACN/demo_media/1_web_client.png")

    # 2. Mở modal đặt hàng (nếu có nút Mua)
    buy_btn = page.locator("button:has-text('Mua')").first
    if buy_btn.count() > 0:
        buy_btn.click()
        time.sleep(1.0)
        page.screenshot(path="c:/DA WEB/DACN/demo_media/2_web_client_order_modal.png")

    # 3. Web Admin
    page.goto("http://localhost:5000/admin", wait_until="networkidle")
    time.sleep(1.5)
    page.screenshot(path="c:/DA WEB/DACN/demo_media/3_web_admin.png")

    # 4. Sơ đồ kiến trúc
    page.goto("http://localhost:5000/diagram", wait_until="networkidle")
    time.sleep(1.5)
    page.screenshot(path="c:/DA WEB/DACN/demo_media/4_diagram.png")

    video_path = page.video.path() if page.video else None
    context.close()
    browser.close()

    if video_path and os.path.exists(video_path):
        target_video = "c:/DA WEB/DACN/demo_media/demo_video.webm"
        if os.path.exists(target_video):
            os.remove(target_video)
        os.rename(video_path, target_video)
        print("VIDEO_SAVED:", target_video)
    print("CAPTURE_DONE")
