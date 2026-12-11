# 02. Nghiệp Vụ Đơn Hàng Nhanh & Import Google Sheets (`App - quản lý bán hàng`)

## 1. Công thức Backend bắt buộc & Bảo toàn lịch sử (`Server-Side Formulas`)

Backend **luôn tự tính và xác thực**, không bao giờ tin số tổng gửi từ client:
- Nếu có `discount_percent` (`0..100`): `discount_amount = round(quantity * unit_sale_price * discount_percent / 100.0, 2)`.
- `revenue = round(quantity * unit_sale_price - discount_amount, 2)`.
- `gross_profit = round(revenue - quantity * unit_cost_price, 2)`.
- `order_month = order_date[:7]` (`YYYY-MM`).
- **Đơn lợi nhuận âm (`gross_profit < 0`):** Vẫn cho phép lưu vào SQLite nhưng tự gắn badge cảnh báo đỏ `"Lỗ gộp"`, hiển thị cảnh báo ngay trong form và liệt kê trong bảng cảnh báo trên Dashboard.

## 2. Chuẩn UX Modal Tạo Đơn Hàng Nhanh (`Quick Order Modal`)

Thiết kế tối giản để nhân viên bán hàng thao tác nhanh dưới 15 giây:
1. **Mã đơn hàng tự động chống trùng:** Ẩn ô nhập tay; hiển thị badge `Mã đơn: Tự động tạo`. Backend chạy vòng lặp kiểm tra `SELECT 1 FROM orders WHERE order_code = ?` sinh mã `DH{YY}{MM}{00001..}` duy nhất trong cùng Transaction.
2. **Tìm khách hàng cũ tự điền:** Ô tìm kiếm `#of-cust-search` lọc realtime theo Tên / SĐT / Mã KH; chọn 1 chạm sẽ tự điền Tên, SĐT, Thành phố, Địa chỉ và khóa read-only kèm nút `Nhập khách mới`.
3. **Tạo khách hàng mới ngay trong đơn (`new_customer` inline):** Khi không chọn khách cũ, người dùng nhập Tên `*`, SĐT, Thành phố `*`, Địa chỉ → backend tự tạo bản ghi trong `customers`, tự sinh mã `KH-XXXX`, tự ánh xạ `city -> region` (`CITY_REGION_MAP`), kiểm tra trùng SĐT trả thông báo hướng dẫn chọn khách cũ.
4. **Thành phố dạng `<select>`:** Hiển thị sẵn 10 thành phố (`Hà Nội`, `TP.HCM`, `Đà Nẵng`, `Hải Phòng`, `Cần Thơ`, `Biên Hòa`, `Vũng Tàu`, `Nha Trang`, `Huế`, `Quy Nhơn`).
5. **Khóa giá bán niêm yết:** Tự chèn `sale_price` của SKU vào ô hiển thị text read-only — **không dùng `<input>` cho phép sửa giá**.
6. **Chọn nhanh giảm giá `10% – 15% – 25%`:** Nhóm nút bấm `Không giảm (0%)` · `10%` · `15%` · `25%` đồng bộ với ô `%`, tự cập nhật realtime Tạm tính, Tiền giảm giá và Tổng thanh toán.
7. **Ẩn toàn bộ trường phụ không cần thiết:** Ẩn Ngày đặt (mặc định hôm nay), Kênh bán (`Website`), Phân khúc, Khu vực (tự suy từ Thành phố), Giá vốn, Phí ship (`0`), Chiến dịch (`Không chiến dịch`), Voucher, Nguồn Traffic (`Direct`), Đánh giá sao, Ghi chú.

## 3. Quy trình Import 1 Chạm Google Sheets / `.xlsx` (Dry-Run Preview)

1. **Tự chuyển đổi link Google Sheets:** Chuyển mọi URL `https://docs.google.com/spreadsheets/d/<ID>/edit...` sang `/export?format=xlsx`, xác thực magic bytes `PK` của file `.xlsx`.
2. **Định vị tiêu đề linh hoạt (`_find_header_row`):** Tự quét dòng 1..20 tìm cột chứa từ khóa bắt buộc (`Mã SKU` + `Tên sản phẩm`, `Mã khách` + `Họ và tên`, `Mã đơn hàng` + `Ngày đặt` + `Mã khách` + `Mã sản phẩm`), xử lý mượt cả sheet có khối KPI phía trên (như sheet `Khách hàng` bắt đầu header từ dòng 8, cột B).
3. **Dry-Run Preview trước khi ghi Transaction:**
   - So sánh bộ 17 trường tạo `fingerprint` để bắt chính xác dòng trùng hoàn toàn trong file (VD: `DH260300498` lặp dòng 5 & 6).
   - Phát hiện mã đơn đã có sẵn trong SQLite (`already_in_db`) để tránh ghi trùng khi import lại lần 2.
   - Cho người dùng chọn: **Tự động bỏ qua dòng trùng** (mặc định) hoặc **Nhập kèm cảnh báo** (gắn hậu tố `-DUP`).
   - Ghi toàn bộ Products → Customers → Campaigns → Orders → Order Items trong **1 SQLite Transaction duy nhất** (lỗi sẽ Rollback sạch).
4. **Export chuẩn tiếng Việt:**
   - Excel `.xlsx`: xuất lại đúng 3 sheet (`Đơn hàng` 23 cột, `Danh mục sản phẩm`, `Khách hàng` kèm khối KPI & bảng phân khúc).
   - CSV: mã hóa `utf-8-sig` (có BOM `\xef\xbb\xbf`) để mở trực tiếp trên Excel Windows không lỗi font tiếng Việt.
