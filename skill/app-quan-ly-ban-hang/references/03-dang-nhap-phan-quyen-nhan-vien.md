# 03. Đăng Nhập, Bảo Mật Mật Khẩu & Phân Quyền Nhân Viên (`Auth & RBAC`)

## 1. Kiến trúc xác thực chạy mượt cả Local & Vercel Serverless

Không dùng thư viện C-extension dễ lỗi biên dịch (như `bcrypt`) và không lưu session trong RAM (vốn mất trạng thái khi Vercel Serverless chuyển container):
- **Băm mật khẩu (`hash_password` / `verify_password`):** Dùng chuẩn `hashlib.pbkdf2_hmac("sha256", ...)` của Python stdlib với **200.000 vòng lặp** + salt ngẫu nhiên 16 byte (`pbkdf2_sha256$200000$<salt>$<hash>`), so sánh chống timing attack bằng `hmac.compare_digest`.
- **Phiên đăng nhập không trạng thái (`Signed HMAC Token`):**
  - Token có cấu trúc `base64url(json_payload).base64url(hmac_sha256_sig)` chứa `uid`, `u` (username), `r` (role), `exp` (hạn 7 ngày).
  - Secret ký lưu trong biến môi trường `SALES_APP_SECRET_KEY` hoặc tự sinh lưu bền vững trong bảng `app_settings` (`auth_secret_key`).
  - Lưu vào Cookie `sales_session` với cờ `HttpOnly=True`, `SameSite="lax"`, `Secure=IS_VERCEL` (và hỗ trợ thêm header `Authorization: Bearer <token>`).
  - Mỗi request đều kiểm tra lại bảng `users` để đảm bảo tài khoản chưa bị khóa (`is_active = 1`) — khóa tài khoản có hiệu lực tức thì.

## 2. Ma trận phân quyền 2 tầng (`admin` vs `staff`)

| Phân hệ / API | Quản trị viên (`admin`) | Nhân viên (`staff`) | Cơ chế bảo vệ |
| :--- | :---: | :---: | :--- |
| Tổng quan, Đơn hàng, Sản phẩm & Kho, CRM, Chiến dịch | Toàn quyền | Truy cập & thao tác | `Depends(require_user)` (chưa login → `401`) |
| Tự đổi mật khẩu (`POST /api/auth/change-password`) | Có | Có | `Depends(require_user)` + kiểm tra mật khẩu cũ |
| **Dữ liệu & Quản trị CSDL SQLite** (`Import / Export / Backup / Restore`) | Hiển thị & Toàn quyền | **Ẩn hoàn toàn trên UI + Chặn API `HTTP 403`** | `#nav-system-btn` ẩn + guard `navigate()` + `Depends(require_admin)` |
| **Nhân viên & Tài khoản người dùng** (`/api/users`) | Hiển thị & CRUD + Khóa/Mở + Đặt lại MK | **Ẩn hoàn toàn trên UI + Chặn API `HTTP 403`** | `#nav-users-btn` ẩn + guard `navigate()` + `Depends(require_admin)` |

## 3. Tài khoản mặc định & Luật bảo vệ tài khoản Quản trị

Khi khởi tạo DB lần đầu (`users` trống), hệ thống tự seed 2 tài khoản:
- **Quản trị viên:** `admin` / `admin123` (`role = 'admin'`)
- **Nhân viên:** `nhanvien` / `123456` (`role = 'staff'`)

**3 rào chắn an toàn bắt buộc trong `UserRepository`:**
1. Chặn tự khóa (`is_active = 0`) hoặc tự hạ quyền (`role = 'staff'`) tài khoản đang đăng nhập (`HTTP 400`).
2. Chặn tự xóa chính mình (`HTTP 400`).
3. Chặn xóa hoặc khóa **Quản trị viên hoạt động cuối cùng** của hệ thống (`HTTP 400`).
