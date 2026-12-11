---
name: app-quan-ly-ban-hang
description: "App - quản lý bán hàng: Dựng Web App bán hàng, CRM, Kho, Auth RBAC bằng FastAPI+SQLite, Import Google Sheets & deploy Vercel."
group: "Lập Trình & Triển Khai Web App"
---

# App - quản lý bán hàng (FastAPI + SQLite + Auth RBAC + Vercel)

<!-- JAVIS_TRIGGER_ARCHIVE_START -->
## Khi nào dùng (Triggers & Ngữ cảnh kích hoạt đầy đủ)

> Quy trình chuẩn đầu-cuối để dựng, tùy biến, kiểm thử và triển khai **Ứng dụng Quản lý Bán hàng, Sản phẩm, Khách hàng (CRM), Marketing & Phân quyền Nhân viên** chạy 1-click trên máy Local (`SQLite WAL`) và đẩy lên **Vercel Production**, tương thích 100% dữ liệu 3 sheet từ Google Sheets (`Đơn hàng`, `Danh mục sản phẩm`, `Khách hàng`).
> TRIGGERS: "App - quản lý bán hàng", "app quan ly ban hang", "tạo app bán hàng", "tao app ban hang", "quản lý bán hàng sqlite", "quan ly ban hang local", "chuyển google sheets sang sqlite", "app bán hàng gemini", "tạo đơn hàng nhanh giảm giá 10% 15% 25%", "phân quyền nhân viên bán hàng", "sales crm sqlite fastapi", "deploy fastapi sqlite vercel".
<!-- JAVIS_TRIGGER_ARCHIVE_END -->

- **Local Golden Repo:** `d:\.LAB A.I\App - quản lý bán hàng` (Git branch `main`, đầy đủ mã nguồn, `run.bat`, `pytest`, `vercel.json`)
- **Bản Production mẫu:** `https://app-ban-hang-gemini.vercel.app`

---

## 1. Bảng Điều Phối Tài Liệu Chuyên Sâu (`references/`)

| Giai Đoạn Thực Thi | Tệp Tham Chiếu Chi Tiết | Nội Dung Cốt Lõi |
| :--- | :--- | :--- |
| **Giai đoạn 1: Kiến trúc & CSDL SQLite** | [`references/01-kien-truc-va-schema-sqlite.md`](./references/01-kien-truc-va-schema-sqlite.md) | 7 bảng chuẩn hóa + `app_settings`, 10 Indexes, 2 SQL Views (`v_customer_performance`, `v_order_flat` 23 cột), mẹo `CAST AS REAL` & WAL. |
| **Giai đoạn 2: Đơn hàng nhanh & Import Sheets** | [`references/02-nghiep-vu-don-hang-va-import-gsheet.md`](./references/02-nghiep-vu-don-hang-va-import-gsheet.md) | Import 1 chạm Google Sheets/Excel (Dry-Run chống trùng), Modal Tạo đơn nhanh (auto mã đơn/mã KH, tìm KH cũ, khóa giá bán, giảm `10%/15%/25%`). |
| **Giai đoạn 3: Đăng nhập & Phân quyền RBAC** | [`references/03-dang-nhap-phan-quyen-nhan-vien.md`](./references/03-dang-nhap-phan-quyen-nhan-vien.md) | PBKDF2-HMAC-SHA256 + Signed HMAC `HttpOnly Cookie`, 2 vai trò `admin` / `staff`, ẩn menu + chặn API `403` cho Dữ liệu SQLite & Quản lý Nhân viên. |
| **Giai đoạn 4: Đóng gói Local, Vercel & QA** | [`references/04-dong-goi-local-va-deploy-vercel-qa.md`](./references/04-dong-goi-local-va-deploy-vercel-qa.md) | Chạy 1-click `run.bat`, cấu hình Vercel (`/tmp/sales_app.db` + `api/index.py` + `vercel.json`), bộ 6 test `pytest` & kiểm định Verify-Loop. |
| **Giai đoạn 5: Tự động tạo App từ Excel bất kỳ** | [`references/05-tu-dong-tao-app-tu-file-excel-bat-ky.md`](./references/05-tu-dong-tao-app-tu-file-excel-bat-ky.md) | Quy trình quét file `.xlsx` người dùng gửi bằng `scripts/inspect_excel_schema.py`, ánh xạ cột/danh mục, sinh App tự động & bàn giao 1-click. |

---

## 2. Quy Trình 6 Bước Tái Lập Nhanh Ứng Dụng Mới Từ File Excel Bất Kỳ

1. **Quét cấu trúc file Excel người dùng gửi (nếu có file `.xlsx` riêng):**
   ```powershell
   python "C:\Users\LG\.gemini\config\skills\app-quan-ly-ban-hang\scripts\inspect_excel_schema.py" "<file_excel_cua_user.xlsx>"
   ```
2. **Khởi tạo nhanh từ Golden Repo cục bộ:**
   ```powershell
   python "C:\Users\LG\.gemini\config\skills\app-quan-ly-ban-hang\scripts\scaffold_from_repo.py" --target "D:\DuAnMoi\app-ban-hang" --brand "Tên Shop Mới" --fresh-db
   ```
2. **Thiết kế / Điều chỉnh Schema SQLite (`app/db/schema.sql`):** Luôn bật `PRAGMA foreign_keys = ON` và `PRAGMA journal_mode = WAL`, tách lớp `Repository` để sẵn sàng nâng cấp sang MySQL/PostgreSQL.
3. **Nạp & Kiểm chứng dữ liệu Google Sheets / `.xlsx`:** Luôn qua bước **Dry-Run Preview** để phát hiện dòng trùng lặp, đơn lợi nhuận âm (`Lỗ gộp`) và lỗi định dạng trước khi ghi bằng Transaction.
4. **Cấu hình Modal Tạo đơn nhanh chuẩn UX:** Tự sinh mã đơn `DHYYMMXXXXX` và mã khách `KH-XXXX`, tìm khách cũ tự điền, chọn Thành phố qua `<select>`, khóa giá bán niêm yết (chỉ hiển thị), giảm giá chọn nhanh `10% – 15% – 25%`, ẩn toàn bộ trường không cần thiết.
5. **Bật xác thực & phân quyền 2 tầng (`admin` vs `staff`):** Nhân viên bị ẩn và chặn `HTTP 403` ở 2 phân hệ **Dữ liệu & Quản trị CSDL SQLite** và **Nhân viên & Tài khoản người dùng**.
6. **Kiểm định QA Gate bắt buộc & Deploy Vercel:** Chạy `python -m pytest -v` (`Exit code 0`), gộp `PRAGMA wal_checkpoint(TRUNCATE)`, kiểm tra `HTTP 200` + mở đọc ảnh chụp trình duyệt (`0` lỗi Console JS), sau đó chạy `vercel deploy --prod --yes`.
