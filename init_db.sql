-- ================================================================
-- HỆ THỐNG CƠ SỞ DỮ LIỆU MYSQL CHO ĐỒ ÁN
-- "Ứng dụng AI dự đoán dữ liệu và cảnh báo sớm tự động qua API"
-- ================================================================

CREATE DATABASE IF NOT EXISTS `inventory_ai_db` 
CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE `inventory_ai_db`;

-- 1. BẢNG DANH MỤC HÀNG HÓA
CREATE TABLE IF NOT EXISTS `products` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `sku` VARCHAR(50) NOT NULL UNIQUE COMMENT 'Mã định danh sản phẩm',
    `product_name` VARCHAR(255) NOT NULL COMMENT 'Tên hàng hóa',
    `category` VARCHAR(100) DEFAULT 'Khác' COMMENT 'Phân loại nhóm hàng',
    `unit` VARCHAR(50) DEFAULT 'Cái' COMMENT 'Đơn vị tính (Hộp, Bao, Chai...)',
    `price` DECIMAL(12, 2) DEFAULT 50000 COMMENT 'Giá bán niêm yết',
    `image_icon` VARCHAR(50) DEFAULT 'fa-box' COMMENT 'Icon FontAwesome dự phòng',
    `image_url` VARCHAR(500) DEFAULT NULL COMMENT 'Đường dẫn URL hình ảnh sản phẩm',
    `min_threshold` INT DEFAULT 10 COMMENT 'Ngưỡng tồn kho tối thiểu an toàn',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. BẢNG LỊCH SỬ BIẾN ĐỘNG TỒN KHO THEO MỐC THỜI GIAN
CREATE TABLE IF NOT EXISTS `stock_history` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `product_id` INT NOT NULL,
    `record_timestamp` DATETIME NOT NULL COMMENT 'Mốc thời gian ghi nhận số lượng tồn kho',
    `stock_count` INT NOT NULL COMMENT 'Số lượng tồn tại thời điểm ghi nhận (Count)',
    `notes` VARCHAR(255) DEFAULT NULL,
    FOREIGN KEY (`product_id`) REFERENCES `products`(`id`) ON DELETE CASCADE,
    INDEX `idx_product_time` (`product_id`, `record_timestamp`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. BẢNG GHI NHẬT KÝ CẢNH BÁO ĐÃ PHÁT ĐI QUA API TELEGRAM
CREATE TABLE IF NOT EXISTS `alert_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `product_id` INT NOT NULL,
    `predicted_burn_rate` DECIMAL(10, 2) COMMENT 'Tốc độ tiêu thụ trung bình (sản phẩm/ngày)',
    `days_remaining` DECIMAL(10, 2) COMMENT 'Số ngày dự báo AI còn lại đến khi Count = 0',
    `http_status_code` INT COMMENT 'HTTP Response Code trả về từ Telegram (200, 429...)',
    `telegram_message_id` VARCHAR(100) DEFAULT NULL,
    `status` VARCHAR(50) DEFAULT 'SENT' COMMENT 'SENT, ACKNOWLEDGED, FAILED',
    `acknowledged_by` VARCHAR(100) DEFAULT NULL,
    `acknowledged_at` DATETIME DEFAULT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`product_id`) REFERENCES `products`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. BẢNG TÀI KHOẢN NGƯỜI DÙNG (PHÂN QUYỀN ADMIN / CUSTOMER & QUÊN MẬT KHẨU)
CREATE TABLE IF NOT EXISTS `accounts` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `username` VARCHAR(50) NOT NULL UNIQUE COMMENT 'Tên đăng nhập',
    `full_name` VARCHAR(100) NOT NULL COMMENT 'Họ và tên đầy đủ',
    `email` VARCHAR(120) UNIQUE COMMENT 'Email khôi phục mật khẩu',
    `phone` VARCHAR(20) DEFAULT NULL COMMENT 'Số điện thoại liên hệ',
    `password_hash` VARCHAR(255) NOT NULL COMMENT 'Mật khẩu đã mã hóa an toàn',
    `role` ENUM('customer', 'admin') NOT NULL DEFAULT 'customer' COMMENT 'Phân quyền: customer hoặc admin',
    `reset_code` VARCHAR(20) DEFAULT NULL COMMENT 'Mã OTP khôi phục mật khẩu',
    `reset_expires_at` DATETIME DEFAULT NULL COMMENT 'Thời hạn hết hiệu lực mã OTP',
    `is_active` TINYINT(1) DEFAULT 1,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ================================================================
-- NẠP DỮ LIỆU MẪU (SEED DATA ĐỂ TEST MÔ HÌNH HỒI QUY AI)
-- ================================================================

-- Xóa dữ liệu cũ nếu chạy lại
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE `alert_logs`;
TRUNCATE TABLE `stock_history`;
TRUNCATE TABLE `products`;
SET FOREIGN_KEY_CHECKS = 1;

-- Thêm 4 mặt hàng đại diện
INSERT INTO `products` (`id`, `sku`, `product_name`, `category`, `unit`, `min_threshold`) VALUES
(1, 'GAO-ST25', 'Gạo thơm ST25 Ông Cua (Túi 5kg)', 'Lương thực', 'Túi', 20),
(2, 'KHAU-TRANG-N95', 'Khẩu trang y tế kháng khuẩn N95', 'Y tế', 'Hộp', 15),
(3, 'SUA-TUOI-1L', 'Sữa tươi tiệt trùng Vinamilk 100% 1L', 'Thực phẩm', 'Hộp', 30),
(4, 'CA-PHE-ROBUSTA', 'Cà phê nguyên chất Robusta Đắk Lắk', 'Đồ uống', 'Gói', 10);

-- Lịch sử tiêu thụ 7 ngày qua của Gạo ST25 (Tiêu thụ mạnh ~12 túi/ngày, tồn kho giảm nhanh -> CẢNH BÁO)
INSERT INTO `stock_history` (`product_id`, `record_timestamp`, `stock_count`, `notes`) VALUES
(1, DATE_SUB(NOW(), INTERVAL 7 DAY), 120, 'Kiểm kê định kỳ ngày 1'),
(1, DATE_SUB(NOW(), INTERVAL 6 DAY), 107, 'Xuất kho bán lẻ'),
(1, DATE_SUB(NOW(), INTERVAL 5 DAY), 96,  'Xuất kho bán lẻ'),
(1, DATE_SUB(NOW(), INTERVAL 4 DAY), 83,  'Xuất kho bán buôn'),
(1, DATE_SUB(NOW(), INTERVAL 3 DAY), 70,  'Xuất kho bán lẻ'),
(1, DATE_SUB(NOW(), INTERVAL 2 DAY), 58,  'Xuất kho bán lẻ'),
(1, DATE_SUB(NOW(), INTERVAL 1 DAY), 45,  'Kiểm kê cuối ngày hôm qua'),
(1, NOW(),                            32,  'Tồn kho hiện tại (Dự kiến hết sau ~2.6 ngày)');

-- Lịch sử tiêu thụ Khẩu trang N95 (Tiêu thụ cực nhanh ~14 hộp/ngày, hiện chỉ còn 22 hộp -> CẢNH BÁO KHẨN CẤP)
INSERT INTO `stock_history` (`product_id`, `record_timestamp`, `stock_count`, `notes`) VALUES
(2, DATE_SUB(NOW(), INTERVAL 7 DAY), 120, 'Nhập hàng đầu tuần'),
(2, DATE_SUB(NOW(), INTERVAL 6 DAY), 105, 'Xuất quầy'),
(2, DATE_SUB(NOW(), INTERVAL 5 DAY), 92,  'Xuất phòng khám'),
(2, DATE_SUB(NOW(), INTERVAL 4 DAY), 76,  'Xuất quầy'),
(2, DATE_SUB(NOW(), INTERVAL 3 DAY), 60,  'Xuất quầy'),
(2, DATE_SUB(NOW(), INTERVAL 2 DAY), 46,  'Xuất quầy'),
(2, DATE_SUB(NOW(), INTERVAL 1 DAY), 31,  'Xuất quầy'),
(2, NOW(),                            18,  'Tồn kho hiện tại (Dự kiến hết sau ~1.2 ngày)');

-- Lịch sử Sữa tươi 1L (Tiêu thụ chậm ~5 hộp/ngày, kho còn 210 hộp -> AN TOÀN, KHÔNG CẢNH BÁO)
INSERT INTO `stock_history` (`product_id`, `record_timestamp`, `stock_count`, `notes`) VALUES
(3, DATE_SUB(NOW(), INTERVAL 7 DAY), 245, 'Nhập hàng đợt mới'),
(3, DATE_SUB(NOW(), INTERVAL 6 DAY), 240, 'Xuất kho'),
(3, DATE_SUB(NOW(), INTERVAL 5 DAY), 234, 'Xuất kho'),
(3, DATE_SUB(NOW(), INTERVAL 4 DAY), 230, 'Xuất kho'),
(3, DATE_SUB(NOW(), INTERVAL 3 DAY), 224, 'Xuất kho'),
(3, DATE_SUB(NOW(), INTERVAL 2 DAY), 219, 'Xuất kho'),
(3, DATE_SUB(NOW(), INTERVAL 1 DAY), 215, 'Xuất kho'),
(3, NOW(),                            210, 'Tồn kho dồi dào (~42 ngày)');

-- Lịch sử Cà phê Robusta (Tiêu thụ ~2.5 gói/ngày, kho còn 40 gói -> AN TOÀN)
INSERT INTO `stock_history` (`product_id`, `record_timestamp`, `stock_count`, `notes`) VALUES
(4, DATE_SUB(NOW(), INTERVAL 7 DAY), 58, 'Kiểm kê định kỳ'),
(4, DATE_SUB(NOW(), INTERVAL 6 DAY), 55, 'Xuất quán'),
(4, DATE_SUB(NOW(), INTERVAL 5 DAY), 52, 'Xuất quán'),
(4, DATE_SUB(NOW(), INTERVAL 4 DAY), 50, 'Xuất bán'),
(4, DATE_SUB(NOW(), INTERVAL 3 DAY), 47, 'Xuất quán'),
(4, DATE_SUB(NOW(), INTERVAL 2 DAY), 44, 'Xuất bán'),
(4, DATE_SUB(NOW(), INTERVAL 1 DAY), 42, 'Xuất quán'),
(4, NOW(),                            40, 'Tồn kho an toàn (~16 ngày)');

