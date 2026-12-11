# 05. Tự Động Tạo App Từ File Excel Bất Kỳ Của Người Dùng (`Excel-to-App SOP`)

Khi bất kỳ người dùng nào tải Repo/Skill này về và gửi **1 file Excel (`.xlsx`) hoặc link Google Sheets** chứa cấu trúc dữ liệu của riêng họ (Khách hàng, Sản phẩm, Đơn hàng, Kho, Chiến dịch...), AI Agent thực hiện đúng 5 bước sau để tự động tạo trọn bộ Web App hoàn chỉnh:

## Bước 1 — Quét Cấu Trúc File Excel Thực Tế (Không Đoán Mò)

Chạy script phân tích schema có sẵn trong Skill:
```powershell
python "%USERPROFILE%\.gemini\config\skills\app-quan-ly-ban-hang\scripts\inspect_excel_schema.py" "<duong_dan_file_excel.xlsx>"
```
Đọc kết quả JSON để nắm chính xác:
- Tên các sheet và dòng chứa tiêu đề thật (`header_row` — tự bắt được cả sheet có KPI phía trên như dòng 8).
- Tên toàn bộ cột, giá trị phân loại (`low_cardinality_values`: Ngành hàng, Kênh bán, Khu vực, Thành phố, Phân khúc, Chiến dịch, Trạng thái...).
- Số dòng trùng hoàn toàn (`exact_duplicate_rows`) và dữ liệu mẫu 3 dòng đầu.

## Bước 2 — Khởi Tạo Khung Dự Án Mới Từ Golden Repo

Chạy script scaffold tạo dự án mới sạch, giữ nguyên toàn bộ kiến trúc FastAPI + SQLite + Auth RBAC + UI 7 màn hình:
```powershell
python "%USERPROFILE%\.gemini\config\skills\app-quan-ly-ban-hang\scripts\scaffold_from_repo.py" --target "<Thu_Muc_Du_An_Moi>" --brand "<Ten_App_Khach_Hang>" --fresh-db
```

## Bước 3 — Ánh Xạ Cột & Mở Rộng Schema Theo Đúng File Excel Người Dùng

Đối chiếu JSON ở Bước 1 với 3 file cốt lõi để tùy biến chính xác:
1. **`app/config.py`:** Cập nhật `ALLOWED_CATEGORIES`, `ALLOWED_UNITS`, `ALLOWED_CHANNELS`, `ALLOWED_SEGMENTS`, `CITY_REGION_MAP`, `DEFAULT_CAMPAIGNS` khớp 100% giá trị thực tế trong file Excel người dùng gửi.
2. **`app/db/schema.sql` & `app/db/repositories.py`:** Nếu file Excel có cột nghiệp vụ bổ sung (VD: `Nhân viên bán`, `Trạng thái thanh toán`, `Hạn sử dụng`, `Nhà cung cấp`), thêm cột vào bảng tương ứng, cập nhật View `v_order_flat` / `v_customer_performance` và Pydantic schema trong `app/schemas/models.py`.
3. **`app/services/import_export.py`:** Cập nhật ánh xạ tên sheet / tên cột trong `parse_xlsx_for_preview()` và `export_excel_workbook()` để Import 1 chạm & Export giữ nguyên cấu trúc file gốc của người dùng.

## Bước 4 — Nạp Dữ Liệu Thực Tế & Kiểm Định `pytest`

1. Import file `.xlsx` người dùng gửi qua API `/api/system/import/preview-xlsx` (Dry-Run Preview) → xác nhận phát hiện dòng trùng / đơn lỗ gộp / 0 lỗi → Commit Transaction vào `data/sales_app.db`.
2. Gộp WAL: `PRAGMA wal_checkpoint(TRUNCATE);`.
3. Chạy `python -m pytest -v` xác nhận `Exit code 0`.

## Bước 5 — Bàn Giao Local 1-Click & Tùy Chọn Deploy Vercel

1. Khởi chạy `python run.py` kiểm tra `HTTP 200`, mở trình duyệt xác minh 0 lỗi Console JS trên cả 2 quyền:
   - `admin` / `admin123` (đủ 7 màn hình)
   - `nhanvien` / `123456` (5 màn hình nghiệp vụ, ẩn Dữ liệu SQLite & Quản lý Nhân viên)
2. Nếu người dùng yêu cầu đưa lên online: chạy `vercel deploy --prod --yes` và kiểm định URL Production.

> **File Excel mẫu chuẩn tham khảo:** Xem `templates/MAU_EXCEL_QUAN_LY_BAN_HANG.xlsx` trong Repository (đủ 3 sheet chuẩn: `Đơn hàng`, `Danh mục sản phẩm`, `Khách hàng`).
