PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- ============================================================================
-- 1. PRODUCTS (Danh mục sản phẩm)
-- ============================================================================
CREATE TABLE IF NOT EXISTS products (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit TEXT NOT NULL,
    cost_price REAL NOT NULL CHECK(cost_price >= 0),
    sale_price REAL NOT NULL CHECK(sale_price >= 0),
    stock_qty INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ============================================================================
-- 2. CUSTOMERS (Khách hàng)
-- ============================================================================
CREATE TABLE IF NOT EXISTS customers (
    customer_code TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    phone TEXT UNIQUE,
    email TEXT UNIQUE,
    gender TEXT CHECK(gender IS NULL OR gender IN ('Nam', 'Nữ', 'Khác')),
    segment TEXT NOT NULL DEFAULT 'Mới' CHECK(segment IN ('Mới', 'Quay lại', 'VIP')),
    city TEXT,
    region TEXT CHECK(region IS NULL OR region IN ('Bắc', 'Trung', 'Nam')),
    address TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ============================================================================
-- 3. CAMPAIGNS (Chiến dịch <-> Mã voucher)
-- ============================================================================
CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_name TEXT NOT NULL UNIQUE,
    voucher_code TEXT UNIQUE,
    description TEXT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ============================================================================
-- 4. ORDERS & ORDER_ITEMS (Đơn hàng - tách Header & Chi tiết)
-- ============================================================================
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_code TEXT NOT NULL UNIQUE,
    order_date TEXT NOT NULL,
    order_month TEXT NOT NULL,
    customer_code TEXT NOT NULL REFERENCES customers(customer_code) ON UPDATE CASCADE ON DELETE RESTRICT,
    customer_segment_snapshot TEXT NOT NULL,
    shipping_city TEXT NOT NULL,
    shipping_region TEXT NOT NULL CHECK(shipping_region IN ('Bắc', 'Trung', 'Nam')),
    shipping_fee REAL NOT NULL DEFAULT 0 CHECK(shipping_fee >= 0),
    channel TEXT NOT NULL,
    campaign_name TEXT NOT NULL DEFAULT 'Không chiến dịch',
    traffic_source TEXT NOT NULL,
    voucher_code TEXT,
    rating INTEGER CHECK(rating IS NULL OR (rating BETWEEN 1 AND 5)),
    note TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    sku TEXT NOT NULL REFERENCES products(sku) ON UPDATE CASCADE ON DELETE RESTRICT,
    product_name_snapshot TEXT NOT NULL,
    category_snapshot TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    unit_sale_price REAL NOT NULL CHECK(unit_sale_price >= 0),
    unit_cost_price REAL NOT NULL CHECK(unit_cost_price >= 0),
    discount_amount REAL NOT NULL DEFAULT 0 CHECK(discount_amount >= 0),
    revenue REAL NOT NULL,
    gross_profit REAL NOT NULL
);

-- ============================================================================
-- 5. INVENTORY_LOGS (Lịch sử nhập/xuất tồn kho)
-- ============================================================================
CREATE TABLE IF NOT EXISTS inventory_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT NOT NULL REFERENCES products(sku) ON UPDATE CASCADE ON DELETE RESTRICT,
    change_type TEXT NOT NULL CHECK(change_type IN ('NHAP_KHO', 'BAN_HANG', 'HOAN_TRA', 'DIEU_CHINH')),
    qty_change INTEGER NOT NULL,
    stock_after INTEGER NOT NULL,
    ref_order_code TEXT,
    note TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ============================================================================
-- 6. APP_SETTINGS (Cấu hình vận hành Local)
-- ============================================================================
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ============================================================================
-- 6b. USERS (Tài khoản đăng nhập Quản trị & Nhân viên)
-- ============================================================================
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,
    phone TEXT,
    role TEXT NOT NULL DEFAULT 'staff' CHECK(role IN ('admin', 'staff')),
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    last_login_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- ============================================================================
-- 7. INDEXES (Tối ưu truy vấn & báo cáo)
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_orders_order_date ON orders(order_date);
CREATE INDEX IF NOT EXISTS idx_orders_order_month ON orders(order_month);
CREATE INDEX IF NOT EXISTS idx_orders_customer_code ON orders(customer_code);
CREATE INDEX IF NOT EXISTS idx_orders_channel ON orders(channel);
CREATE INDEX IF NOT EXISTS idx_orders_campaign_name ON orders(campaign_name);
CREATE INDEX IF NOT EXISTS idx_orders_traffic_source ON orders(traffic_source);
CREATE INDEX IF NOT EXISTS idx_orders_shipping_region ON orders(shipping_region);
CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_sku ON order_items(sku);
CREATE INDEX IF NOT EXISTS idx_inventory_logs_sku ON inventory_logs(sku);

-- ============================================================================
-- 8. SQL VIEWS (Thay thế công thức Google Sheets)
-- ============================================================================
DROP VIEW IF EXISTS v_customer_performance;
CREATE VIEW v_customer_performance AS
WITH order_agg AS (
    SELECT
        o.id AS order_id,
        o.customer_code,
        o.order_date,
        o.rating,
        COALESCE(SUM(oi.quantity), 0) AS order_quantity,
        COALESCE(SUM(oi.revenue), 0.0) AS order_revenue,
        COALESCE(SUM(oi.gross_profit), 0.0) AS order_gross_profit
    FROM orders o
    LEFT JOIN order_items oi ON oi.order_id = o.id
    GROUP BY o.id
)
SELECT
    c.customer_code,
    c.full_name,
    c.phone,
    c.email,
    c.gender,
    c.segment,
    c.city,
    c.region,
    c.address,
    COUNT(DISTINCT oa.order_id) AS order_count,
    COALESCE(SUM(oa.order_quantity), 0) AS total_quantity,
    COALESCE(SUM(oa.order_revenue), 0.0) AS total_revenue,
    COALESCE(SUM(oa.order_gross_profit), 0.0) AS total_gross_profit,
    CASE
        WHEN COUNT(DISTINCT oa.order_id) > 0
        THEN COALESCE(SUM(oa.order_revenue), 0.0) / COUNT(DISTINCT oa.order_id)
        ELSE 0.0
    END AS avg_order_value,
    MAX(oa.order_date) AS last_order_date,
    AVG(oa.rating) AS avg_rating,
    c.created_at,
    c.updated_at
FROM customers c
LEFT JOIN order_agg oa ON oa.customer_code = c.customer_code
GROUP BY c.customer_code;

DROP VIEW IF EXISTS v_order_flat;
CREATE VIEW v_order_flat AS
SELECT
    o.order_code,
    o.order_month,
    o.order_date,
    o.customer_code,
    o.customer_segment_snapshot,
    o.shipping_city,
    o.shipping_region,
    oi.sku,
    oi.product_name_snapshot,
    oi.category_snapshot,
    oi.quantity,
    oi.unit_sale_price,
    oi.unit_cost_price,
    oi.discount_amount,
    oi.revenue,
    oi.gross_profit,
    o.shipping_fee,
    o.channel,
    o.campaign_name,
    o.traffic_source,
    o.voucher_code,
    o.rating,
    c.full_name AS customer_name
FROM orders o
INNER JOIN order_items oi ON oi.order_id = o.id
INNER JOIN customers c ON c.customer_code = o.customer_code;
