# 04. Đóng Gói 1-Click Local, Deploy Vercel & Kiểm Định QA (`Deployment & QA`)

## 1. Đóng gói chạy 1-Click trên Windows (`run.bat` & `run.py`)

- `run.bat`: Kiểm tra `python`, tự cài thư viện còn thiếu từ `requirements.txt`, sau đó chạy `python run.py`.
- `run.py`: Gọi `get_db().init_db()`, hỗ trợ cờ `--import-gsheet` (tự nạp dữ liệu từ Google Sheets nguồn nếu bảng `orders` trống), `--port`, `--no-browser`, tự mở trình duyệt tại `http://127.0.0.1:8000` sau 1.4 giây.

## 2. Triển khai FastAPI + SQLite lên Vercel Production

Hệ thống file `/var/task` của Vercel là **Read-Only**, chỉ duy nhất `/tmp` cho phép ghi. Áp dụng đúng 4 điểm sau để chạy 0 lỗi ngay lần deploy đầu:

1. **Phát hiện môi trường Vercel (`app/config.py`):**
   - `IS_VERCEL = os.environ.get("VERCEL") == "1"`
   - Khi `IS_VERCEL=True`: đặt `DEFAULT_DB_PATH = Path("/tmp/sales_app.db")` và `BACKUP_DIR = Path("/tmp/backups")`.
2. **Tự sao chép DB mẫu vào `/tmp` (`app/db/database.py`):**
   - Trong `ensure_dirs()`: nếu `IS_VERCEL and not self.db_path.exists() and BUNDLED_DB_PATH.exists()` → `shutil.copy2(BUNDLED_DB_PATH, self.db_path)`.
   - Không gọi `STATIC_DIR.mkdir(...)` vô điều kiện trên `/var/task`; kiểm tra `if not STATIC_DIR.exists():` trước.
3. **Gộp WAL & đóng gói `vercel.json` + `api/index.py`:**
   - Trước khi deploy, bắt buộc chạy `PRAGMA wal_checkpoint(TRUNCATE);` trên `data/sales_app.db` và loại trừ `*.db-wal`, `*.db-shm`, `tests/`, `data/backups/` trong `.vercelignore`.
   - `api/index.py` import `app` và gọi `get_db().init_db()` ngay lúc khởi tạo module.
   - `vercel.json` dùng `@vercel/python` với `"includeFiles": ["app/**", "data/sales_app.db"]` và route `/(.*) -> api/index.py`.
4. **Lệnh triển khai chuẩn (Vercel CLI):**
   ```powershell
   vercel deploy --prod --yes --name <project-slug-khong-dau>
   ```
   *(Lưu ý minh bạch với người dùng: `/tmp/sales_app.db` lưu dữ liệu khi container warm và quay về bản snapshot đóng gói khi cold-start; cần lưu vĩnh viễn online thì chuyển lớp Repository sang Turso/Supabase/Postgres.)*

## 3. Bộ 6 bài kiểm thử tự động `pytest` & Vòng lặp QA Mắt Thật

Trước khi bàn giao bất kỳ thay đổi nào, bắt buộc đạt đủ 3 cổng:
1. **Chạy `python -m pytest -v` (`Exit code 0`, 6/6 PASSED):**
   - `test_schema_pragmas_views_and_seed_campaigns` (WAL, FK ON, 8 chiến dịch, View 23 cột)
   - `test_import_source_google_sheet_dedup_kpi_and_formulas` (bắt đúng 1 dòng trùng `DH260300498`, 2 đơn lỗ gộp, khớp công thức 100%)
   - `test_crud_business_rules_snapshots_and_fk_locks` (CRUD, snapshot bất biến, khóa xóa cứng FK `409`)
   - `test_export_xlsx_csv_and_backup_restore` (Excel 3 sheet, CSV BOM `utf-8-sig`, backup/restore `.db`)
   - `test_quick_order_inline_new_customer_auto_codes_and_percent_discount` (khách mới inline, mã đơn không trùng, giảm `15%/25%`)
   - `test_auth_login_rbac_and_employee_user_management` (`401` khi chưa login, `403` cho staff ở `/api/users` & `/api/system/backup|export`, đổi MK, khóa tài khoản, chống tự xóa Admin)
2. **Kiểm tra HTTP 200 thực tế** trên Local (`127.0.0.1:8000`) và Production URL (`*.vercel.app`).
3. **Verify-Loop trực quan trên trình duyệt:** Đăng nhập kiểm tra cả 2 vai trò (`admin` thấy đủ 7 mục; `nhanvien` ẩn sạch 2 mục quản trị), mở modal tạo đơn, chụp ảnh và **đọc ảnh bằng `read_file`**, xác nhận `0` lỗi Console JS và `0` lỗi mạng.
