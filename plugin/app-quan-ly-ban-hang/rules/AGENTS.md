# Luật Vận Hành Plugin — App - quản lý bán hàng

1. **Chuẩn SQLite An Toàn:** Mọi kết nối DB bắt buộc bật `PRAGMA foreign_keys = ON` và `PRAGMA journal_mode = WAL`, dùng 100% SQL Parameterized Queries và Transaction cho thao tác đa bảng.
2. **Backend Tự Tính Toán & Bảo Toàn Snapshot:** Luôn tính `Doanh thu`, `Lợi nhuận gộp`, `Tháng` ở phía server; đổi giá SKU hay địa chỉ khách hàng không làm thay đổi đơn hàng lịch sử; chặn xóa cứng SKU/Khách đã có đơn.
3. **Import Có Dry-Run Preview:** Luôn quét phát hiện dòng trùng lặp, đơn lỗ gộp và lỗi định dạng trước khi ghi vào SQLite.
4. **Phân Quyền Chặt Chẽ 2 Tầng (`admin` vs `staff`):** Tài khoản nhân viên (`staff`) bắt buộc bị ẩn trên giao diện và bị chặn `HTTP 403` ở tầng API đối với mục **Dữ liệu & Quản trị CSDL SQLite** và **Nhân viên & Tài khoản người dùng**.
5. **Kiểm Định Trước Khi Bàn Giao:** Chạy `python -m pytest -v` (`Exit code 0`), gộp `PRAGMA wal_checkpoint(TRUNCATE)` trước khi deploy Vercel, và kiểm tra thực tế giao diện 0 lỗi Console JS.
