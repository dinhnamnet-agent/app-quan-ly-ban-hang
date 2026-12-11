# App - quản lý bán hàng (`App bán hàng - Gemini`)

Ứng dụng Quản lý Bán hàng, Sản phẩm & Tồn kho, Khách hàng (CRM 360°), Hiệu quả Marketing, Đăng nhập & Phân quyền Nhân viên chạy **1-click trên máy Local (FastAPI + SQLite WAL)** và triển khai tức thì lên **Vercel Production** — đóng gói trọn bộ kèm **Antigravity Skill**, **Antigravity Plugin** và công cụ cài đặt.

- **GitHub Repository:** https://github.com/dinhnamnet-agent/app-quan-ly-ban-hang
- **Bản Live Demo (Vercel):** https://app-ban-hang-gemini.vercel.app
- **File Excel mẫu chuẩn 3 sheet:** [templates/MAU_EXCEL_QUAN_LY_BAN_HANG.xlsx](./templates/MAU_EXCEL_QUAN_LY_BAN_HANG.xlsx)
- **Hướng dẫn cài đặt & sử dụng Skill chi tiết:** [HUONG_DAN_CAI_DAT_VA_SU_DUNG_SKILL.md](./HUONG_DAN_CAI_DAT_VA_SU_DUNG_SKILL.md)

---

## Tính năng nổi bật
1. **Tổng quan Kinh doanh (Dashboard):** Bộ lọc đa chiều, 6 thẻ KPI, 5 biểu đồ Chart.js, cảnh báo đơn lỗ gộp & sản phẩm tồn kho thấp, hỗ trợ **Dark / Light mode**.
2. **Tạo đơn hàng nhanh chuẩn UX:** Tự sinh mã đơn (`DHYYMMXXXXX`) & mã khách (`KH-XXXX`) chống trùng, tìm khách cũ tự điền, danh sách Thành phố `<select>`, khóa giá bán niêm yết, chọn nhanh giảm giá **`10% – 15% – 25%`**, tự động tính Doanh thu & Lợi nhuận gộp ở Backend, cảnh báo `"Lỗ gộp"`.
3. **Danh mục Sản phẩm & Tồn kho:** Quản lý SKU, Biên lãi %, tổng SL bán/doanh thu, nhập/điều chỉnh tồn kho ghi log `inventory_logs`, bật/tắt tự động trừ tồn kho, chặn xóa cứng SKU đã có đơn.
4. **CRM & Hồ sơ Khách hàng 360°:** Tái hiện đủ 5 KPI + bảng phân khúc từ SQL View `v_customer_performance`, xem toàn bộ lịch sử đơn từng khách trong Drawer 360°.
5. **Chiến dịch, Voucher & Traffic:** Quản lý 8+ cặp Chiến dịch ↔ Voucher, báo cáo tỷ lệ giảm giá & biên lợi nhuận theo Chiến dịch và Nguồn traffic.
6. **Import 1 chạm Google Sheets / `.xlsx` & Quản trị SQLite:** Dry-Run Preview chống trùng (bắt chính xác dòng trùng `DH260300498`), Export lại Excel `.xlsx` đủ 3 sheet & CSV `utf-8-sig`, Sao lưu & Khôi phục `.db` 1 chạm.
7. **Đăng nhập & Phân quyền 2 tầng (`PBKDF2-SHA256` + `HttpOnly Signed Cookie`):**
   - **Quản trị viên (`admin` / `admin123`):** Toàn quyền + Tạo/Sửa/Khóa/Xóa tài khoản nhân viên + Quản trị SQLite.
   - **Nhân viên (`nhanvien` / `123456`):** 5 màn hình nghiệp vụ + Tự đổi mật khẩu; **ẩn hoàn toàn trên giao diện và chặn HTTP 403** ở 2 mục *Dữ liệu & SQLite* và *Nhân viên & Tài khoản*.

---

## Khởi chạy nhanh

### 1. Chạy ứng dụng Local (Windows 1-Click)
Nhấn đúp **`run.bat`** hoặc chạy:
```powershell
python -m pip install -r requirements.txt
python run.py
```
Mở trình duyệt tại **`http://127.0.0.1:8000`**.

### 2. Cài đặt Skill / Plugin vào Antigravity
Nhấn đúp **`install_skill.bat`** hoặc chạy:
```powershell
# Cài Global Skill
python tools\install_skill.py --mode skill

# Hoặc cài trọn gói Antigravity Plugin (kèm Rules & Logo)
python tools\install_skill.py --mode plugin
```

### 3. Chạy kiểm thử tự động (`pytest`)
```powershell
python -m pytest -v
```
