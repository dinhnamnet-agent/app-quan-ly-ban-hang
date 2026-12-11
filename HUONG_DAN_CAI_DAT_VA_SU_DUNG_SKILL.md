# Hướng Dẫn Cài Đặt & Sử Dụng Skill `App - quản lý bán hàng`

Tài liệu này hướng dẫn từng bước cách cài đặt **Repo**, **Skill**, **Plugin** và các công cụ đi kèm của bộ **`App - quản lý bán hàng`** (FastAPI + SQLite3 + Auth RBAC + Google Sheets Import + Vercel Deploy) trên mọi máy tính chạy Antigravity.

---

## 1. Thành phần đóng gói trong Repository

| Thành phần | Đường dẫn trong Repo | Vai trò |
| :--- | :--- | :--- |
| **Ứng dụng Web hoàn chỉnh** | `app/`, `api/`, `data/sales_app.db` | FastAPI + SQLite (WAL, FK ON), 7 màn hình (Dashboard, Đơn hàng nhanh, Sản phẩm & Kho, CRM 360°, Chiến dịch, Dữ liệu SQLite, Nhân viên), Dark/Light mode. |
| **Bộ Skill Antigravity chuẩn Javis** | `skill/app-quan-ly-ban-hang/` | `SKILL.md` (UTF-8 0 BOM, description `<= 145` ký tự) + 5 sổ tay `references/01..05` + 2 script `scripts/inspect_excel_schema.py` & `scripts/scaffold_from_repo.py`. |
| **Gói Plugin Antigravity** | `plugin/app-quan-ly-ban-hang/` | `plugin.json`, `assets/logo.svg`, `rules/AGENTS.md` (5 thiết luật vận hành), `skills/app-quan-ly-ban-hang/`. |
| **File Excel mẫu chuẩn 3 sheet** | `templates/MAU_EXCEL_QUAN_LY_BAN_HANG.xlsx` | File Excel mẫu đầy đủ cấu trúc 3 sheet (`Đơn hàng`, `Danh mục sản phẩm`, `Khách hàng`) để người dùng gửi làm mẫu tạo App mới. |
| **Công cụ cài đặt & khởi chạy 1-Click** | `run.bat`, `run.py`, `install_skill.bat`, `tools/install_skill.py` | Chạy app local 1 chạm, cài Skill/Plugin 1 chạm, khởi tạo dự án mới từ Golden Repo. |
| **Bộ kiểm thử tự động & Deploy Vercel** | `tests/test_app.py`, `vercel.json`, `.vercelignore`, `requirements.txt` | 6 bài test `pytest` (schema, import chống trùng, CRUD, snapshot, tạo đơn nhanh, Auth RBAC `401/403`) + cấu hình Vercel Serverless. |

---

## 2. Yêu cầu môi trường & Công cụ cần thiết

1. **Python 3.11+** (`python --version`)
2. **Git** (`git --version`)
3. **Thư viện Python** (cài 1 lệnh):
   ```powershell
   python -m pip install -r requirements.txt
   ```
4. **Vercel CLI** *(chỉ cần khi muốn deploy online lên Vercel)*:
   ```powershell
   npm install -g vercel
   vercel login
   ```

---

## 3. Cách cài đặt Skill / Plugin vào Antigravity

### Cách 1: Cài nhanh 1-Click trên Windows (Khuyên dùng)
1. Clone hoặc tải Repo về máy:
   ```powershell
   git clone https://github.com/dinhnamnet-agent/app-quan-ly-ban-hang.git "App - quan ly ban hang"
   cd "App - quan ly ban hang"
   ```
2. Nhấn đúp **`install_skill.bat`** (hoặc chạy dòng lệnh bên dưới):
   - **Cài dạng Global Skill** (khuyên dùng nếu đang dùng `agy-skill-hub` FTS5):
     ```powershell
     python tools\install_skill.py --mode skill
     ```
     → Cài vào: `%USERPROFILE%\.gemini\config\skills\app-quan-ly-ban-hang\`
   - **Hoặc cài dạng trọn gói Antigravity Plugin** (kèm `plugin.json` + `rules/AGENTS.md` + `logo.svg`):
     ```powershell
     python tools\install_skill.py --mode plugin
     ```
     → Cài vào: `%USERPROFILE%\.gemini\config\plugins\app-quan-ly-ban-hang\` *(script tự dọn bản skill rời để tránh trùng lặp)*.

### Cách 2: Đồng bộ chỉ mục tìm kiếm `agy-skill-hub` (nếu có dùng Javis Hybrid Router)
Mở khung chat Antigravity và gõ:
> *"Đồng bộ chỉ mục skill (`agy_sync_and_audit_skills`) và kiểm tra skill `app-quan-ly-ban-hang`"*

---

## 4. Cách chạy Ứng dụng trên máy Local (1-Click)

1. Nhấn đúp **`run.bat`** (hoặc chạy `python run.py`).
2. Trình duyệt tự mở tại **`http://127.0.0.1:8000`**.
3. **Tài khoản đăng nhập mặc định:**
   - **Quản trị viên (`admin`):** `admin` / `admin123` *(đủ 7 màn hình, bao gồm Dữ liệu SQLite & Quản lý Nhân viên)*
   - **Nhân viên (`staff`):** `nhanvien` / `123456` *(5 màn hình nghiệp vụ; tự động ẩn & chặn API `403` ở Dữ liệu SQLite và Quản lý Nhân viên)*
4. Sau khi đăng nhập, vào **Đổi MK** ở góc dưới Sidebar để đổi mật khẩu riêng.

---

## 5. Cách sử dụng Skill `App - quản lý bán hàng` để tự động tạo App từ File Excel bất kỳ

Sau khi cài đặt Skill (hoặc Plugin), bất kỳ người dùng nào chỉ cần gửi **File Excel (`.xlsx`)** chứa dữ liệu Sản phẩm, Khách hàng, Đơn hàng của riêng họ (hoặc chỉnh theo file mẫu [`templates/MAU_EXCEL_QUAN_LY_BAN_HANG.xlsx`](./templates/MAU_EXCEL_QUAN_LY_BAN_HANG.xlsx)) và gõ lệnh tự nhiên trong Antigravity:

- **Mẫu lệnh tạo App tự động từ file Excel riêng:**
  > *"Dùng skill `App - quản lý bán hàng`, đọc file Excel `D:\Data\ban_hang_shop_toi.xlsx`, tự động ánh xạ cấu trúc Khách hàng / Sản phẩm / Đơn hàng và dựng trọn bộ Web App tên `Shop ABC` chạy Local SQLite + đăng nhập phân quyền nhân viên + deploy Vercel."*
- **AI sẽ tự động chạy các công cụ đóng gói sẵn trong Skill:**
  1. Quét toàn bộ sheet/cột/dòng trùng trong file Excel của bạn:
     ```powershell
     python "%USERPROFILE%\.gemini\config\skills\app-quan-ly-ban-hang\scripts\inspect_excel_schema.py" "D:\Data\ban_hang_shop_toi.xlsx"
     ```
  2. Khởi tạo dự án mới sạch từ Golden Repo:
     ```powershell
     python "%USERPROFILE%\.gemini\config\skills\app-quan-ly-ban-hang\scripts\scaffold_from_repo.py" --target "D:\Projects\shop-abc" --brand "Shop ABC" --fresh-db
     ```
  3. Cập nhật ánh xạ cột/danh mục/thành phố theo file Excel thực tế, import bằng Dry-Run Preview, chạy `pytest` xác nhận `Exit code 0`, và mở trình duyệt bàn giao.

---

## 6. Triển khai (Deploy) lên Vercel Production

1. Gộp WAL SQLite trước khi đẩy code để toàn bộ dữ liệu nằm gọn trong `data/sales_app.db`:
   ```powershell
   python -c "import sqlite3; c=sqlite3.connect('data/sales_app.db'); print(c.execute('PRAGMA wal_checkpoint(TRUNCATE);').fetchall()); c.close()"
   ```
2. Chạy kiểm thử tự động xác nhận `6 passed`:
   ```powershell
   python -m pytest -v
   ```
3. Triển khai Production:
   ```powershell
   vercel deploy --prod --yes
   ```
   *(Lưu ý: Trên Vercel Serverless, `data/sales_app.db` tự sao chép sang `/tmp/sales_app.db` để ghi khi container đang chạy; nếu cần lưu vĩnh viễn trên Cloud, kết nối lớp Repository sang Turso hoặc Supabase Postgres.)*
