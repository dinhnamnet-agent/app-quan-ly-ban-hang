# 01. Kiến Trúc Phân Lớp & Thiết Kế CSDL SQLite (`App - quản lý bán hàng`)

## 1. Kiến trúc thư mục chuẩn (Clean Repository Pattern — sẵn sàng nâng cấp MySQL)

Toàn bộ logic truy vấn SQL được cô lập trong lớp `app/db/repositories.py` và kết nối đặt trong `app/db/database.py`. Các router FastAPI chỉ nhận request Pydantic (`app/schemas/models.py`) và gọi repository — không viết SQL rải rác ở tầng route.

```text
App - quản lý bán hàng/
├── api/index.py                  # ASGI entrypoint cho Vercel Serverless
├── app/
│   ├── config.py                 # Paths, danh mục chuẩn, CITY_REGION_MAP, IS_VERCEL
│   ├── main.py                   # FastAPI app, exception handler, StaticFiles, routers
│   ├── db/
│   │   ├── schema.sql            # 7 bảng chuẩn hóa + app_settings + Indexes + 2 Views
│   │   ├── database.py           # SQLite3 manager (WAL, FK ON, seed, Backup/Restore)
│   │   └── repositories.py       # Settings/Product/Customer/Campaign/Order/Dashboard/User Repos
│   ├── schemas/models.py         # Pydantic v2 validators
│   ├── services/
│   │   ├── auth.py               # PBKDF2-HMAC-SHA256 + Signed HMAC Cookie + RBAC Depends
│   │   └── import_export.py      # Google Sheets fetch, Dry-Run Preview, Excel 3-sheet & CSV BOM
│   ├── routers/                  # auth, users, dashboard, orders, products, customers, campaigns, system
│   ├── templates/index.html      # SPA 7 màn hình (Tailwind + Chart.js + Dark/Light + Login)
│   └── static/                   # css/styles.css, js/utils.js, js/charts.js, js/app.js
├── data/sales_app.db             # File SQLite chính (kèm data/backups/)
├── tests/test_app.py             # 6 bài kiểm thử tự động pytest
├── run.py / run.bat              # Khởi chạy 1-click trên Windows
├── vercel.json / .vercelignore   # Cấu hình deploy Vercel
└── requirements.txt
```

## 2. Thiết kế 7 bảng chuẩn hóa & Snapshot lịch sử (`SQLite Schema`)

Luôn bật hai PRAGMA ngay khi mở kết nối:
- `PRAGMA foreign_keys = ON;`
- `PRAGMA journal_mode = WAL;`

| Bảng | Khóa chính / Khóa ngoại | Thiết luật nghiệp vụ bắt buộc |
| :--- | :--- | :--- |
| `products` | `sku TEXT PRIMARY KEY` | `cost_price >= 0`, `sale_price >= 0`, `stock_qty`, `is_active`. Chặn xóa cứng nếu đã có trong `order_items`. |
| `customers` | `customer_code TEXT PRIMARY KEY` | `phone UNIQUE`, `email UNIQUE`, `segment IN ('Mới','Quay lại','VIP')`, `region IN ('Bắc','Trung','Nam')`. Chặn xóa cứng nếu đã có `orders`. |
| `campaigns` | `id INTEGER PK`, `campaign_name UNIQUE`, `voucher_code UNIQUE` | Seed mặc định 8 cặp Chiến dịch ↔ Voucher gốc (`Không chiến dịch` ↔ `NULL`, `Black Friday` ↔ `BF2025`, ...). |
| `orders` | `id PK`, `order_code UNIQUE`, `customer_code FK` | Lưu `customer_segment_snapshot`, `shipping_city` (riêng từng đơn, gồm cả `Quy Nhơn`), `shipping_region`, `order_month = YYYY-MM`. |
| `order_items` | `id PK`, `order_id FK CASCADE`, `sku FK RESTRICT` | Lưu `product_name_snapshot`, `category_snapshot`, `unit_sale_price`, `unit_cost_price`, `revenue`, `gross_profit`. Đổi giá SKU không làm sai đơn cũ. |
| `inventory_logs` | `id PK`, `sku FK RESTRICT` | Ghi vết `NHAP_KHO`, `BAN_HANG`, `HOAN_TRA`, `DIEU_CHINH` cùng `qty_change`, `stock_after`, `ref_order_code`. |
| `users` | `id PK`, `username UNIQUE`, `email UNIQUE` | Lưu `role IN ('admin','staff')`, `password_hash` PBKDF2, `is_active`, `last_login_at`. |

## 3. Hai SQL Views thay thế công thức Google Sheets & Bẫy kỹ thuật SQLite

1. **View `v_customer_performance` (chống đếm đúp đơn đa SKU):**
   - Bắt buộc gom `order_items` theo `order_id` trong CTE `order_agg` **TRƯỚC** khi `LEFT JOIN` sang `customers`.
   - Nếu join thẳng `customers -> orders -> order_items` rồi chạy `AVG(orders.rating)`, đơn nhiều SKU sẽ bị tính trọng số sai.
2. **View `v_order_flat` (khớp đủ 23 cột Export Excel):**
   - Nối `orders + order_items + customers` theo đúng thứ tự 23 cột của sheet `Đơn hàng` để tra cứu và xuất `.xlsx` / CSV (`utf-8-sig`).
3. **Bẫy chia nguyên trong SQLite (`Integer Division Trap`):**
   - Khi tính biên lợi nhuận `margin_pct`, luôn ép kiểu thực `CAST(p.sale_price - p.cost_price AS REAL) / CAST(p.sale_price AS REAL) * 100.0` (nếu bỏ `CAST`, SQLite chia 2 số nguyên ra `0.0`).
4. **Gộp WAL trước khi copy / deploy (`WAL Checkpoint`):**
   - Chạy `PRAGMA wal_checkpoint(TRUNCATE);` trước khi đóng gói hoặc upload `data/sales_app.db` để 100% bản ghi nằm gọn trong 1 file `.db`.
