from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime
from typing import Any

from app.config import CITY_REGION_MAP
from app.db.database import DatabaseManager


class RepositoryError(Exception):
    """Domain/business error raised by repository layer."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


class SettingsRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_all(self) -> dict[str, str]:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def get(self, key: str, default: str = "") -> str:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else default

    def set(self, key: str, value: str) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, str(value), _now_str()),
            )


class ProductRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_products(
        self,
        search: str | None = None,
        category: str | None = None,
        active_only: bool | None = None,
        low_stock_threshold: int | None = None,
        low_stock_only: bool = False,
        sort_by: str = "sku",
        sort_dir: str = "asc",
    ) -> list[dict[str, Any]]:
        allowed_sorts = {
            "sku": "p.sku",
            "name": "p.name",
            "category": "p.category",
            "cost_price": "p.cost_price",
            "sale_price": "p.sale_price",
            "margin_pct": "margin_pct",
            "stock_qty": "p.stock_qty",
            "total_sold": "total_sold",
            "total_revenue": "total_revenue",
        }
        order_col = allowed_sorts.get(sort_by, "p.sku")
        direction = "DESC" if str(sort_dir).lower() == "desc" else "ASC"

        where: list[str] = []
        params: list[Any] = []
        if search:
            like = f"%{search.strip()}%"
            where.append("(p.sku LIKE ? OR p.name LIKE ? OR p.category LIKE ?)")
            params.extend([like, like, like])
        if category:
            where.append("p.category = ?")
            params.append(category)
        if active_only is not None:
            where.append("p.is_active = ?")
            params.append(1 if active_only else 0)
        if low_stock_only and low_stock_threshold is not None:
            where.append("p.is_active = 1 AND p.stock_qty <= ?")
            params.append(low_stock_threshold)

        where_sql = f"WHERE {' AND '.join(where)}" if where else ""
        sql = f"""
            SELECT
                p.sku,
                p.name,
                p.category,
                p.unit,
                p.cost_price,
                p.sale_price,
                p.stock_qty,
                p.is_active,
                p.created_at,
                p.updated_at,
                CASE
                    WHEN p.sale_price > 0
                    THEN ROUND((CAST(p.sale_price - p.cost_price AS REAL) / CAST(p.sale_price AS REAL)) * 100.0, 2)
                    ELSE 0.0
                END AS margin_pct,
                COALESCE(sales.total_sold, 0) AS total_sold,
                COALESCE(sales.total_revenue, 0.0) AS total_revenue,
                COALESCE(sales.total_gross_profit, 0.0) AS total_gross_profit,
                COALESCE(sales.order_count, 0) AS order_count
            FROM products p
            LEFT JOIN (
                SELECT
                    sku,
                    SUM(quantity) AS total_sold,
                    SUM(revenue) AS total_revenue,
                    SUM(gross_profit) AS total_gross_profit,
                    COUNT(DISTINCT order_id) AS order_count
                FROM order_items
                GROUP BY sku
            ) sales ON sales.sku = p.sku
            {where_sql}
            ORDER BY {order_col} {direction}, p.sku ASC
        """
        with self.db.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_by_sku(self, sku: str) -> dict[str, Any] | None:
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT
                    p.*,
                    CASE
                        WHEN p.sale_price > 0
                        THEN ROUND((CAST(p.sale_price - p.cost_price AS REAL) / CAST(p.sale_price AS REAL)) * 100.0, 2)
                        ELSE 0.0
                    END AS margin_pct,
                    COALESCE(s.total_sold, 0) AS total_sold,
                    COALESCE(s.total_revenue, 0.0) AS total_revenue,
                    COALESCE(s.total_gross_profit, 0.0) AS total_gross_profit
                FROM products p
                LEFT JOIN (
                    SELECT sku, SUM(quantity) AS total_sold, SUM(revenue) AS total_revenue,
                           SUM(gross_profit) AS total_gross_profit
                    FROM order_items GROUP BY sku
                ) s ON s.sku = p.sku
                WHERE p.sku = ?
                """,
                (sku,),
            ).fetchone()
            return _row_to_dict(row)

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        sku = data["sku"].strip().upper()
        now = _now_str()
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO products (sku, name, category, unit, cost_price, sale_price, stock_qty, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sku,
                        data["name"],
                        data["category"],
                        data["unit"],
                        float(data["cost_price"]),
                        float(data["sale_price"]),
                        int(data.get("stock_qty", 0)),
                        int(data.get("is_active", 1)),
                        now,
                        now,
                    ),
                )
                if int(data.get("stock_qty", 0)) > 0:
                    conn.execute(
                        """
                        INSERT INTO inventory_logs (sku, change_type, qty_change, stock_after, note, created_at)
                        VALUES (?, 'NHAP_KHO', ?, ?, 'Tồn kho ban đầu khi tạo SKU', ?)
                        """,
                        (sku, int(data["stock_qty"]), int(data["stock_qty"]), now),
                    )
        except sqlite3.IntegrityError as exc:
            raise RepositoryError(f"Mã SKU '{sku}' đã tồn tại.", 409) from exc
        return self.get_by_sku(sku)  # type: ignore[return-value]

    def update(self, sku: str, data: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_by_sku(sku)
        if not existing:
            raise RepositoryError(f"Không tìm thấy sản phẩm mã '{sku}'.", 404)

        fields = ["name", "category", "unit", "cost_price", "sale_price", "is_active"]
        updates = []
        params: list[Any] = []
        for f in fields:
            if f in data and data[f] is not None:
                updates.append(f"{f} = ?")
                params.append(data[f])
        if not updates:
            return existing

        updates.append("updated_at = ?")
        params.append(_now_str())
        params.append(sku)

        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE products SET {', '.join(updates)} WHERE sku = ?", params
            )
        return self.get_by_sku(sku)  # type: ignore[return-value]

    def delete(self, sku: str) -> None:
        existing = self.get_by_sku(sku)
        if not existing:
            raise RepositoryError(f"Không tìm thấy sản phẩm mã '{sku}'.", 404)
        with self.db.transaction() as conn:
            ref = conn.execute(
                "SELECT COUNT(*) AS cnt FROM order_items WHERE sku = ?", (sku,)
            ).fetchone()
            if ref and ref["cnt"] > 0:
                raise RepositoryError(
                    f"Không thể xóa cứng SKU '{sku}' vì đã phát sinh {ref['cnt']} dòng đơn hàng. "
                    "Hãy chuyển trạng thái sang 'Ngừng kinh doanh'.",
                    409,
                )
            conn.execute("DELETE FROM inventory_logs WHERE sku = ?", (sku,))
            conn.execute("DELETE FROM products WHERE sku = ?", (sku,))

    def adjust_stock(
        self,
        sku: str,
        change_type: str,
        qty_change: int,
        note: str | None = None,
        ref_order_code: str | None = None,
    ) -> dict[str, Any]:
        if qty_change == 0:
            raise RepositoryError("Số lượng thay đổi phải khác 0.", 400)
        now = _now_str()
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT sku, stock_qty FROM products WHERE sku = ?", (sku,)
            ).fetchone()
            if not row:
                raise RepositoryError(f"Không tìm thấy sản phẩm mã '{sku}'.", 404)
            current = int(row["stock_qty"])
            signed_delta = qty_change
            if change_type == "NHAP_KHO" and signed_delta < 0:
                signed_delta = abs(signed_delta)
            elif change_type == "BAN_HANG" and signed_delta > 0:
                signed_delta = -abs(signed_delta)
            elif change_type == "HOAN_TRA" and signed_delta < 0:
                signed_delta = abs(signed_delta)

            new_stock = current + signed_delta
            if new_stock < 0 and change_type != "BAN_HANG":
                raise RepositoryError(
                    f"Tồn kho không đủ để điều chỉnh (hiện tại: {current}, thay đổi: {signed_delta}).",
                    400,
                )

            conn.execute(
                "UPDATE products SET stock_qty = ?, updated_at = ? WHERE sku = ?",
                (new_stock, now, sku),
            )
            conn.execute(
                """
                INSERT INTO inventory_logs (sku, change_type, qty_change, stock_after, ref_order_code, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (sku, change_type, signed_delta, new_stock, ref_order_code, note, now),
            )
        return self.get_by_sku(sku)  # type: ignore[return-value]

    def list_inventory_logs(
        self, sku: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        params: list[Any] = []
        where_sql = ""
        if sku:
            where_sql = "WHERE l.sku = ?"
            params.append(sku)
        params.append(min(max(limit, 1), 500))
        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT l.*, p.name AS product_name, p.unit
                FROM inventory_logs l
                LEFT JOIN products p ON p.sku = l.sku
                {where_sql}
                ORDER BY l.id DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
            return [dict(r) for r in rows]


class CustomerRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def generate_next_code(self, conn: sqlite3.Connection | None = None) -> str:
        def _query(c: sqlite3.Connection) -> str:
            rows = c.execute("SELECT customer_code FROM customers").fetchall()
            max_num = 0
            for r in rows:
                m = re.search(r"(\d+)$", r["customer_code"] or "")
                if m:
                    max_num = max(max_num, int(m.group(1)))
            return f"KH-{max_num + 1:04d}"

        if conn is not None:
            return _query(conn)
        with self.db.connection() as c:
            return _query(c)

    def get_kpi_and_segments(self) -> dict[str, Any]:
        with self.db.connection() as conn:
            summary = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_customers,
                    SUM(CASE WHEN order_count > 0 THEN 1 ELSE 0 END) AS customers_with_orders,
                    SUM(CASE WHEN segment = 'VIP' THEN 1 ELSE 0 END) AS vip_count,
                    SUM(CASE WHEN segment = 'Quay lại' THEN 1 ELSE 0 END) AS returning_count,
                    SUM(CASE WHEN segment = 'Mới' THEN 1 ELSE 0 END) AS new_count,
                    COALESCE(SUM(order_count), 0) AS total_orders,
                    COALESCE(SUM(total_revenue), 0.0) AS total_revenue,
                    COALESCE(SUM(total_gross_profit), 0.0) AS total_gross_profit
                FROM v_customer_performance
                """
            ).fetchone()
            total_c = int(summary["total_customers"] or 0)
            vip_c = int(summary["vip_count"] or 0)
            ret_c = int(summary["returning_count"] or 0)
            new_c = int(summary["new_count"] or 0)
            total_rev = float(summary["total_revenue"] or 0.0)
            total_orders = int(summary["total_orders"] or 0)
            with_orders = int(summary["customers_with_orders"] or 0)

            seg_rows = conn.execute(
                """
                SELECT
                    segment,
                    COUNT(*) AS customer_count,
                    COALESCE(SUM(order_count), 0) AS order_count,
                    COALESCE(SUM(total_revenue), 0.0) AS total_revenue,
                    COALESCE(SUM(total_gross_profit), 0.0) AS total_gross_profit
                FROM v_customer_performance
                GROUP BY segment
                ORDER BY CASE segment WHEN 'VIP' THEN 1 WHEN 'Quay lại' THEN 2 ELSE 3 END
                """
            ).fetchall()

            return {
                "total_customers": total_c,
                "customers_with_orders": with_orders,
                "customers_with_orders_pct": round(with_orders / total_c * 100, 2) if total_c else 0.0,
                "vip_count": vip_c,
                "vip_pct": round(vip_c / total_c * 100, 2) if total_c else 0.0,
                "returning_count": ret_c,
                "returning_pct": round(ret_c / total_c * 100, 2) if total_c else 0.0,
                "new_count": new_c,
                "new_pct": round(new_c / total_c * 100, 2) if total_c else 0.0,
                "total_orders": total_orders,
                "total_revenue": round(total_rev, 2),
                "total_gross_profit": round(float(summary["total_gross_profit"] or 0.0), 2),
                "avg_revenue_per_customer": round(total_rev / total_c, 2) if total_c else 0.0,
                "segments": [dict(r) for r in seg_rows],
            }

    def list_customers(
        self,
        search: str | None = None,
        segment: str | None = None,
        region: str | None = None,
        city: str | None = None,
        sort_by: str = "customer_code",
        sort_dir: str = "asc",
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        allowed_sorts = {
            "customer_code": "customer_code",
            "full_name": "full_name",
            "segment": "segment",
            "city": "city",
            "region": "region",
            "order_count": "order_count",
            "total_quantity": "total_quantity",
            "total_revenue": "total_revenue",
            "total_gross_profit": "total_gross_profit",
            "avg_order_value": "avg_order_value",
            "last_order_date": "last_order_date",
            "avg_rating": "avg_rating",
        }
        order_col = allowed_sorts.get(sort_by, "customer_code")
        direction = "DESC" if str(sort_dir).lower() == "desc" else "ASC"

        where: list[str] = []
        params: list[Any] = []
        if search:
            like = f"%{search.strip()}%"
            where.append(
                "(customer_code LIKE ? OR full_name LIKE ? OR phone LIKE ? OR email LIKE ? OR city LIKE ?)"
            )
            params.extend([like, like, like, like, like])
        if segment:
            where.append("segment = ?")
            params.append(segment)
        if region:
            where.append("region = ?")
            params.append(region)
        if city:
            where.append("city = ?")
            params.append(city)

        where_sql = f"WHERE {' AND '.join(where)}" if where else ""
        page = max(1, page)
        page_size = min(max(1, page_size), 500)
        offset = (page - 1) * page_size

        with self.db.connection() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM v_customer_performance {where_sql}", params
            ).fetchone()["cnt"]
            rows = conn.execute(
                f"""
                SELECT * FROM v_customer_performance
                {where_sql}
                ORDER BY {order_col} {direction}, customer_code ASC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            ).fetchall()

        return {
            "items": [dict(r) for r in rows],
            "total": int(total),
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (int(total) + page_size - 1) // page_size),
            "kpi": self.get_kpi_and_segments(),
        }

    def get_by_code(self, customer_code: str) -> dict[str, Any] | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM v_customer_performance WHERE customer_code = ?",
                (customer_code,),
            ).fetchone()
            return _row_to_dict(row)

    def get_profile_360(self, customer_code: str) -> dict[str, Any]:
        profile = self.get_by_code(customer_code)
        if not profile:
            raise RepositoryError(f"Không tìm thấy khách hàng '{customer_code}'.", 404)
        with self.db.connection() as conn:
            orders = conn.execute(
                """
                SELECT
                    o.*,
                    COALESCE(SUM(oi.quantity), 0) AS total_quantity,
                    COALESCE(SUM(oi.discount_amount), 0.0) AS total_discount,
                    COALESCE(SUM(oi.revenue), 0.0) AS total_revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS total_gross_profit,
                    COUNT(oi.id) AS item_count
                FROM orders o
                LEFT JOIN order_items oi ON oi.order_id = o.id
                WHERE o.customer_code = ?
                GROUP BY o.id
                ORDER BY o.order_date DESC, o.id DESC
                """,
                (customer_code,),
            ).fetchall()
            order_list = [dict(o) for o in orders]
            if order_list:
                ids = [o["id"] for o in order_list]
                placeholders = ",".join("?" for _ in ids)
                item_rows = conn.execute(
                    f"SELECT * FROM order_items WHERE order_id IN ({placeholders}) ORDER BY id ASC",
                    ids,
                ).fetchall()
                by_order: dict[int, list[dict[str, Any]]] = {}
                for it in item_rows:
                    by_order.setdefault(it["order_id"], []).append(dict(it))
                for o in order_list:
                    o["items"] = by_order.get(o["id"], [])
                    o["is_loss"] = float(o["total_gross_profit"]) < 0
            channel_stats = conn.execute(
                """
                SELECT o.channel, COUNT(DISTINCT o.id) AS order_count, COALESCE(SUM(oi.revenue), 0.0) AS revenue
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                WHERE o.customer_code = ?
                GROUP BY o.channel
                ORDER BY revenue DESC
                """,
                (customer_code,),
            ).fetchall()
        return {
            "customer": profile,
            "orders": order_list,
            "channels": [dict(c) for c in channel_stats],
        }

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        now = _now_str()
        with self.db.transaction() as conn:
            code = (data.get("customer_code") or "").strip().upper()
            if not code:
                code = self.generate_next_code(conn)
            phone = data.get("phone")
            email = data.get("email")
            if phone:
                dup = conn.execute(
                    "SELECT customer_code FROM customers WHERE phone = ?", (phone,)
                ).fetchone()
                if dup:
                    raise RepositoryError(
                        f"Số điện thoại '{phone}' đã thuộc khách hàng {dup['customer_code']}.",
                        409,
                    )
            if email:
                dup = conn.execute(
                    "SELECT customer_code FROM customers WHERE LOWER(email) = LOWER(?)",
                    (email,),
                ).fetchone()
                if dup:
                    raise RepositoryError(
                        f"Email '{email}' đã thuộc khách hàng {dup['customer_code']}.",
                        409,
                    )
            try:
                conn.execute(
                    """
                    INSERT INTO customers (
                        customer_code, full_name, phone, email, gender, segment,
                        city, region, address, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        code,
                        data["full_name"],
                        phone,
                        email,
                        data.get("gender"),
                        data.get("segment") or "Mới",
                        data.get("city"),
                        data.get("region"),
                        data.get("address"),
                        now,
                        now,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise RepositoryError(
                    f"Không thể tạo khách hàng '{code}': dữ liệu bị trùng mã/SĐT/Email.",
                    409,
                ) from exc
        return self.get_by_code(code)  # type: ignore[return-value]

    def update(self, customer_code: str, data: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_by_code(customer_code)
        if not existing:
            raise RepositoryError(f"Không tìm thấy khách hàng '{customer_code}'.", 404)

        with self.db.transaction() as conn:
            if "phone" in data and data["phone"]:
                dup = conn.execute(
                    "SELECT customer_code FROM customers WHERE phone = ? AND customer_code != ?",
                    (data["phone"], customer_code),
                ).fetchone()
                if dup:
                    raise RepositoryError(
                        f"Số điện thoại '{data['phone']}' đã thuộc khách hàng {dup['customer_code']}.",
                        409,
                    )
            if "email" in data and data["email"]:
                dup = conn.execute(
                    "SELECT customer_code FROM customers WHERE LOWER(email) = LOWER(?) AND customer_code != ?",
                    (data["email"], customer_code),
                ).fetchone()
                if dup:
                    raise RepositoryError(
                        f"Email '{data['email']}' đã thuộc khách hàng {dup['customer_code']}.",
                        409,
                    )

            fields = [
                "full_name",
                "phone",
                "email",
                "gender",
                "segment",
                "city",
                "region",
                "address",
            ]
            updates = []
            params: list[Any] = []
            for f in fields:
                if f in data:
                    updates.append(f"{f} = ?")
                    params.append(data[f])
            if not updates:
                return existing
            updates.append("updated_at = ?")
            params.append(_now_str())
            params.append(customer_code)
            conn.execute(
                f"UPDATE customers SET {', '.join(updates)} WHERE customer_code = ?",
                params,
            )
        return self.get_by_code(customer_code)  # type: ignore[return-value]

    def delete(self, customer_code: str) -> None:
        existing = self.get_by_code(customer_code)
        if not existing:
            raise RepositoryError(f"Không tìm thấy khách hàng '{customer_code}'.", 404)
        with self.db.transaction() as conn:
            ref = conn.execute(
                "SELECT COUNT(*) AS cnt FROM orders WHERE customer_code = ?",
                (customer_code,),
            ).fetchone()
            if ref and ref["cnt"] > 0:
                raise RepositoryError(
                    f"Không thể xóa cứng khách hàng '{customer_code}' vì đã có {ref['cnt']} đơn hàng lịch sử.",
                    409,
                )
            conn.execute(
                "DELETE FROM customers WHERE customer_code = ?", (customer_code,)
            )


class CampaignRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_campaigns(self, include_inactive: bool = True) -> list[dict[str, Any]]:
        where_sql = "" if include_inactive else "WHERE is_active = 1"
        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM campaigns
                {where_sql}
                ORDER BY CASE WHEN campaign_name = 'Không chiến dịch' THEN 0 ELSE 1 END, campaign_name ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        now = _now_str()
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO campaigns (campaign_name, voucher_code, description, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data["campaign_name"],
                        data.get("voucher_code"),
                        data.get("description"),
                        int(data.get("is_active", 1)),
                        now,
                        now,
                    ),
                )
                row = conn.execute(
                    "SELECT * FROM campaigns WHERE id = ?", (cur.lastrowid,)
                ).fetchone()
                return dict(row)
        except sqlite3.IntegrityError as exc:
            raise RepositoryError(
                "Tên chiến dịch hoặc mã voucher đã tồn tại.", 409
            ) from exc

    def update(self, campaign_id: int, data: dict[str, Any]) -> dict[str, Any]:
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT * FROM campaigns WHERE id = ?", (campaign_id,)
            ).fetchone()
            if not existing:
                raise RepositoryError("Không tìm thấy chiến dịch.", 404)
            updates = []
            params: list[Any] = []
            for f in ("campaign_name", "voucher_code", "description", "is_active"):
                if f in data:
                    val = data[f]
                    if isinstance(val, str):
                        val = val.strip() or None
                    updates.append(f"{f} = ?")
                    params.append(val)
            if not updates:
                return dict(existing)
            updates.append("updated_at = ?")
            params.append(_now_str())
            params.append(campaign_id)
            try:
                conn.execute(
                    f"UPDATE campaigns SET {', '.join(updates)} WHERE id = ?", params
                )
            except sqlite3.IntegrityError as exc:
                raise RepositoryError(
                    "Tên chiến dịch hoặc mã voucher bị trùng.", 409
                ) from exc
            row = conn.execute(
                "SELECT * FROM campaigns WHERE id = ?", (campaign_id,)
            ).fetchone()
            return dict(row)

    def delete(self, campaign_id: int) -> None:
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT * FROM campaigns WHERE id = ?", (campaign_id,)
            ).fetchone()
            if not existing:
                raise RepositoryError("Không tìm thấy chiến dịch.", 404)
            if existing["campaign_name"] == "Không chiến dịch":
                raise RepositoryError(
                    "Không thể xóa chiến dịch mặc định 'Không chiến dịch'.", 400
                )
            ref = conn.execute(
                "SELECT COUNT(*) AS cnt FROM orders WHERE campaign_name = ?",
                (existing["campaign_name"],),
            ).fetchone()
            if ref and ref["cnt"] > 0:
                raise RepositoryError(
                    f"Không thể xóa chiến dịch đang gắn với {ref['cnt']} đơn hàng. Hãy tắt trạng thái hoạt động.",
                    409,
                )
            conn.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))

    def get_analytics(
        self,
        month: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        channel: str | None = None,
    ) -> dict[str, Any]:
        where: list[str] = []
        params: list[Any] = []
        if month:
            where.append("o.order_month = ?")
            params.append(month)
        if date_from:
            where.append("o.order_date >= ?")
            params.append(date_from)
        if date_to:
            where.append("o.order_date <= ?")
            params.append(date_to)
        if channel:
            where.append("o.channel = ?")
            params.append(channel)
        where_sql = f"WHERE {' AND '.join(where)}" if where else ""

        with self.db.connection() as conn:
            camp_rows = conn.execute(
                f"""
                SELECT
                    o.campaign_name,
                    COALESCE(MAX(c.voucher_code), MAX(o.voucher_code)) AS voucher_code,
                    COUNT(DISTINCT o.id) AS order_count,
                    COALESCE(SUM(oi.quantity), 0) AS total_quantity,
                    COALESCE(SUM(oi.quantity * oi.unit_sale_price), 0.0) AS gross_sales,
                    COALESCE(SUM(oi.discount_amount), 0.0) AS total_discount,
                    COALESCE(SUM(oi.revenue), 0.0) AS net_revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                LEFT JOIN campaigns c ON c.campaign_name = o.campaign_name
                {where_sql}
                GROUP BY o.campaign_name
                ORDER BY net_revenue DESC
                """,
                params,
            ).fetchall()

            traffic_rows = conn.execute(
                f"""
                SELECT
                    o.traffic_source,
                    COUNT(DISTINCT o.id) AS order_count,
                    COALESCE(SUM(oi.quantity), 0) AS total_quantity,
                    COALESCE(SUM(oi.quantity * oi.unit_sale_price), 0.0) AS gross_sales,
                    COALESCE(SUM(oi.discount_amount), 0.0) AS total_discount,
                    COALESCE(SUM(oi.revenue), 0.0) AS net_revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY o.traffic_source
                ORDER BY net_revenue DESC
                """,
                params,
            ).fetchall()

        def _enrich(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
            out = []
            for r in rows:
                d = dict(r)
                gs = float(d["gross_sales"] or 0.0)
                nr = float(d["net_revenue"] or 0.0)
                td = float(d["total_discount"] or 0.0)
                gp = float(d["gross_profit"] or 0.0)
                d["discount_rate_pct"] = round(td / gs * 100.0, 2) if gs > 0 else 0.0
                d["profit_margin_pct"] = round(gp / nr * 100.0, 2) if nr > 0 else 0.0
                out.append(d)
            return out

        return {
            "campaigns_catalog": self.list_campaigns(include_inactive=True),
            "by_campaign": _enrich(camp_rows),
            "by_traffic_source": _enrich(traffic_rows),
        }


class OrderRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def generate_next_code(
        self, order_date: str, conn: sqlite3.Connection | None = None
    ) -> str:
        yy = order_date[2:4]
        mm = order_date[5:7]
        prefix = f"DH{yy}{mm}"

        def _query(c: sqlite3.Connection) -> str:
            rows = c.execute(
                "SELECT order_code FROM orders WHERE order_code LIKE ?",
                (f"{prefix}%",),
            ).fetchall()
            max_seq = 0
            for r in rows:
                tail = (r["order_code"] or "")[len(prefix) :]
                if tail.isdigit():
                    max_seq = max(max_seq, int(tail))
            seq = max_seq + 1
            while True:
                candidate = f"{prefix}{seq:05d}"
                exists = c.execute(
                    "SELECT 1 FROM orders WHERE order_code = ?", (candidate,)
                ).fetchone()
                if not exists:
                    return candidate
                seq += 1

        if conn is not None:
            return _query(conn)
        with self.db.connection() as c:
            return _query(c)

    def _compute_items(
        self, conn: sqlite3.Connection, raw_items: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        computed: list[dict[str, Any]] = []
        for item in raw_items:
            sku = item["sku"].strip().upper()
            prod = conn.execute(
                "SELECT sku, name, category, sale_price, cost_price FROM products WHERE sku = ?",
                (sku,),
            ).fetchone()
            if not prod:
                raise RepositoryError(f"Mã sản phẩm '{sku}' không tồn tại.", 400)
            qty = int(item["quantity"])
            if qty <= 0:
                raise RepositoryError("Số lượng sản phẩm phải lớn hơn 0.", 400)
            sale_price = (
                float(item["unit_sale_price"])
                if item.get("unit_sale_price") is not None
                else float(prod["sale_price"])
            )
            cost_price = (
                float(item["unit_cost_price"])
                if item.get("unit_cost_price") is not None
                else float(prod["cost_price"])
            )
            if item.get("discount_percent") is not None:
                pct = float(item["discount_percent"])
                if pct < 0 or pct > 100:
                    raise RepositoryError("Phần trăm giảm giá phải từ 0% đến 100%.", 400)
                discount = round(qty * sale_price * pct / 100.0, 2)
            else:
                discount = float(item.get("discount_amount") or 0.0)
            if discount < 0:
                raise RepositoryError("Giảm giá không được âm.", 400)
            revenue = round(qty * sale_price - discount, 2)
            gross_profit = round(revenue - qty * cost_price, 2)
            computed.append(
                {
                    "sku": sku,
                    "product_name_snapshot": prod["name"],
                    "category_snapshot": prod["category"],
                    "quantity": qty,
                    "unit_sale_price": sale_price,
                    "unit_cost_price": cost_price,
                    "discount_amount": discount,
                    "revenue": revenue,
                    "gross_profit": gross_profit,
                }
            )
        return computed

    def _is_auto_deduct(self, conn: sqlite3.Connection) -> bool:
        row = conn.execute(
            "SELECT value FROM app_settings WHERE key = 'auto_deduct_stock'"
        ).fetchone()
        return bool(row and row["value"] == "1")

    def list_orders(
        self,
        search: str | None = None,
        month: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        channel: str | None = None,
        campaign_name: str | None = None,
        traffic_source: str | None = None,
        region: str | None = None,
        city: str | None = None,
        rating: str | None = None,
        loss_only: bool = False,
        segment: str | None = None,
        category: str | None = None,
        sort_by: str = "order_date",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        allowed_sorts = {
            "order_code": "order_code",
            "order_date": "order_date",
            "customer_name": "customer_name",
            "total_quantity": "total_quantity",
            "total_revenue": "total_revenue",
            "total_gross_profit": "total_gross_profit",
            "shipping_fee": "shipping_fee",
            "channel": "channel",
            "rating": "rating",
            "id": "id",
        }
        order_col = allowed_sorts.get(sort_by, "order_date")
        direction = "ASC" if str(sort_dir).lower() == "asc" else "DESC"

        where: list[str] = []
        params: list[Any] = []
        if search:
            like = f"%{search.strip()}%"
            where.append(
                """(
                    o.order_code LIKE ?
                    OR c.full_name LIKE ?
                    OR c.phone LIKE ?
                    OR o.customer_code LIKE ?
                    OR EXISTS (
                        SELECT 1 FROM order_items oi2
                        WHERE oi2.order_id = o.id
                          AND (oi2.sku LIKE ? OR oi2.product_name_snapshot LIKE ?)
                    )
                )"""
            )
            params.extend([like, like, like, like, like, like])
        if month:
            where.append("o.order_month = ?")
            params.append(month)
        if date_from:
            where.append("o.order_date >= ?")
            params.append(date_from)
        if date_to:
            where.append("o.order_date <= ?")
            params.append(date_to)
        if channel:
            where.append("o.channel = ?")
            params.append(channel)
        if campaign_name:
            where.append("o.campaign_name = ?")
            params.append(campaign_name)
        if traffic_source:
            where.append("o.traffic_source = ?")
            params.append(traffic_source)
        if region:
            where.append("o.shipping_region = ?")
            params.append(region)
        if city:
            where.append("o.shipping_city = ?")
            params.append(city)
        if segment:
            where.append("o.customer_segment_snapshot = ?")
            params.append(segment)
        if category:
            where.append(
                "EXISTS (SELECT 1 FROM order_items oi3 WHERE oi3.order_id = o.id AND oi3.category_snapshot = ?)"
            )
            params.append(category)
        if rating:
            if rating == "unrated":
                where.append("o.rating IS NULL")
            elif rating.isdigit():
                where.append("o.rating = ?")
                params.append(int(rating))

        where_sql = f"WHERE {' AND '.join(where)}" if where else ""
        having_sql = "HAVING COALESCE(SUM(oi.gross_profit), 0.0) < 0" if loss_only else ""

        base_cte = f"""
            WITH filtered_orders AS (
                SELECT
                    o.id,
                    o.order_code,
                    o.order_date,
                    o.order_month,
                    o.customer_code,
                    c.full_name AS customer_name,
                    c.phone AS customer_phone,
                    o.customer_segment_snapshot,
                    o.shipping_city,
                    o.shipping_region,
                    o.shipping_fee,
                    o.channel,
                    o.campaign_name,
                    o.traffic_source,
                    o.voucher_code,
                    o.rating,
                    o.note,
                    o.created_at,
                    COUNT(oi.id) AS item_count,
                    COALESCE(SUM(oi.quantity), 0) AS total_quantity,
                    COALESCE(SUM(oi.discount_amount), 0.0) AS total_discount,
                    COALESCE(SUM(oi.revenue), 0.0) AS total_revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS total_gross_profit,
                    GROUP_CONCAT(oi.product_name_snapshot, ' | ') AS product_summary,
                    GROUP_CONCAT(oi.sku, ', ') AS sku_summary
                FROM orders o
                JOIN customers c ON c.customer_code = o.customer_code
                LEFT JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY o.id
                {having_sql}
            )
        """

        page = max(1, page)
        page_size = min(max(1, page_size), 500)
        offset = (page - 1) * page_size

        with self.db.connection() as conn:
            agg = conn.execute(
                f"""
                {base_cte}
                SELECT
                    COUNT(*) AS total,
                    COALESCE(SUM(total_revenue), 0.0) AS sum_revenue,
                    COALESCE(SUM(total_gross_profit), 0.0) AS sum_gross_profit,
                    SUM(CASE WHEN total_gross_profit < 0 THEN 1 ELSE 0 END) AS loss_count
                FROM filtered_orders
                """,
                params,
            ).fetchone()
            rows = conn.execute(
                f"""
                {base_cte}
                SELECT * FROM filtered_orders
                ORDER BY {order_col} {direction}, id DESC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            ).fetchall()

            items_list = [dict(r) for r in rows]
            if items_list:
                ids = [r["id"] for r in items_list]
                ph = ",".join("?" for _ in ids)
                item_rows = conn.execute(
                    f"SELECT * FROM order_items WHERE order_id IN ({ph}) ORDER BY id ASC",
                    ids,
                ).fetchall()
                by_id: dict[int, list[dict[str, Any]]] = {}
                for it in item_rows:
                    by_id.setdefault(it["order_id"], []).append(dict(it))
                for r in items_list:
                    r["items"] = by_id.get(r["id"], [])
                    r["is_loss"] = float(r["total_gross_profit"]) < 0

        total = int(agg["total"] or 0)
        return {
            "items": items_list,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
            "summary": {
                "total_revenue": round(float(agg["sum_revenue"] or 0.0), 2),
                "total_gross_profit": round(float(agg["sum_gross_profit"] or 0.0), 2),
                "loss_count": int(agg["loss_count"] or 0),
            },
        }

    def get_by_id(self, order_id: int) -> dict[str, Any] | None:
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT
                    o.*,
                    c.full_name AS customer_name,
                    c.phone AS customer_phone,
                    c.email AS customer_email,
                    c.address AS customer_address
                FROM orders o
                JOIN customers c ON c.customer_code = o.customer_code
                WHERE o.id = ?
                """,
                (order_id,),
            ).fetchone()
            if not row:
                return None
            order = dict(row)
            items = conn.execute(
                "SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC",
                (order_id,),
            ).fetchall()
            order["items"] = [dict(i) for i in items]
            order["total_quantity"] = sum(int(i["quantity"]) for i in order["items"])
            order["total_discount"] = round(
                sum(float(i["discount_amount"]) for i in order["items"]), 2
            )
            order["total_revenue"] = round(
                sum(float(i["revenue"]) for i in order["items"]), 2
            )
            order["total_gross_profit"] = round(
                sum(float(i["gross_profit"]) for i in order["items"]), 2
            )
            order["is_loss"] = order["total_gross_profit"] < 0
            return order

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        now = _now_str()
        order_date = data.get("order_date") or date.today().strftime("%Y-%m-%d")
        order_month = order_date[:7]
        shipping_city = data["shipping_city"].strip()
        shipping_region = data.get("shipping_region") or CITY_REGION_MAP.get(shipping_city, "Nam")

        with self.db.transaction() as conn:
            customer_code = (data.get("customer_code") or "").strip().upper()
            new_cust_data = data.get("new_customer")

            if customer_code:
                cust = conn.execute(
                    "SELECT customer_code, segment, city, region FROM customers WHERE customer_code = ?",
                    (customer_code,),
                ).fetchone()
                if not cust:
                    raise RepositoryError(
                        f"Không tìm thấy khách hàng '{customer_code}'.", 400
                    )
            elif new_cust_data:
                phone = new_cust_data.get("phone")
                if phone:
                    dup = conn.execute(
                        "SELECT customer_code, full_name FROM customers WHERE phone = ?",
                        (phone,),
                    ).fetchone()
                    if dup:
                        raise RepositoryError(
                            f"Số điện thoại '{phone}' đã thuộc khách hàng {dup['customer_code']} ({dup['full_name']}). "
                            "Vui lòng tìm và chọn khách hàng này ở mục Khách hàng cũ.",
                            409,
                        )
                cust_city = (new_cust_data.get("city") or shipping_city).strip()
                cust_region = CITY_REGION_MAP.get(cust_city, shipping_region)
                customer_code = CustomerRepository(self.db).generate_next_code(conn)
                conn.execute(
                    """
                    INSERT INTO customers (
                        customer_code, full_name, phone, email, gender, segment,
                        city, region, address, created_at, updated_at
                    ) VALUES (?, ?, ?, NULL, NULL, 'Mới', ?, ?, ?, ?, ?)
                    """,
                    (
                        customer_code,
                        new_cust_data["full_name"].strip(),
                        phone,
                        cust_city,
                        cust_region,
                        new_cust_data.get("address"),
                        now,
                        now,
                    ),
                )
                cust = conn.execute(
                    "SELECT customer_code, segment, city, region FROM customers WHERE customer_code = ?",
                    (customer_code,),
                ).fetchone()
            else:
                raise RepositoryError(
                    "Vui lòng chọn khách hàng cũ hoặc nhập thông tin khách hàng mới.", 400
                )

            order_code = (data.get("order_code") or "").strip().upper()
            if not order_code:
                order_code = self.generate_next_code(order_date, conn)

            computed_items = self._compute_items(conn, data["items"])
            seg_snapshot = (
                data.get("customer_segment_snapshot") or cust["segment"] or "Mới"
            )

            try:
                cur = conn.execute(
                    """
                    INSERT INTO orders (
                        order_code, order_date, order_month, customer_code,
                        customer_segment_snapshot, shipping_city, shipping_region,
                        shipping_fee, channel, campaign_name, traffic_source,
                        voucher_code, rating, note, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_code,
                        order_date,
                        order_month,
                        cust["customer_code"],
                        seg_snapshot,
                        shipping_city,
                        shipping_region,
                        float(data.get("shipping_fee") or 0.0),
                        data.get("channel") or "Website",
                        data.get("campaign_name") or "Không chiến dịch",
                        data.get("traffic_source") or "Direct",
                        data.get("voucher_code"),
                        data.get("rating"),
                        data.get("note"),
                        now,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise RepositoryError(
                    f"Mã đơn hàng '{order_code}' đã tồn tại.", 409
                ) from exc

            order_id = int(cur.lastrowid)
            auto_deduct = self._is_auto_deduct(conn)
            for it in computed_items:
                conn.execute(
                    """
                    INSERT INTO order_items (
                        order_id, sku, product_name_snapshot, category_snapshot,
                        quantity, unit_sale_price, unit_cost_price,
                        discount_amount, revenue, gross_profit
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        it["sku"],
                        it["product_name_snapshot"],
                        it["category_snapshot"],
                        it["quantity"],
                        it["unit_sale_price"],
                        it["unit_cost_price"],
                        it["discount_amount"],
                        it["revenue"],
                        it["gross_profit"],
                    ),
                )
                if auto_deduct:
                    cur_stock = int(
                        conn.execute(
                            "SELECT stock_qty FROM products WHERE sku = ?", (it["sku"],)
                        ).fetchone()["stock_qty"]
                    )
                    new_stock = cur_stock - it["quantity"]
                    conn.execute(
                        "UPDATE products SET stock_qty = ?, updated_at = ? WHERE sku = ?",
                        (new_stock, now, it["sku"]),
                    )
                    conn.execute(
                        """
                        INSERT INTO inventory_logs (sku, change_type, qty_change, stock_after, ref_order_code, note, created_at)
                        VALUES (?, 'BAN_HANG', ?, ?, ?, 'Tự động trừ tồn kho khi tạo đơn', ?)
                        """,
                        (it["sku"], -it["quantity"], new_stock, order_code, now),
                    )
        return self.get_by_id(order_id)  # type: ignore[return-value]

    def update(self, order_id: int, data: dict[str, Any]) -> dict[str, Any]:
        now = _now_str()
        order_date = data["order_date"]
        order_month = order_date[:7]

        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT * FROM orders WHERE id = ?", (order_id,)
            ).fetchone()
            if not existing:
                raise RepositoryError("Không tìm thấy đơn hàng.", 404)

            cust = conn.execute(
                "SELECT customer_code, segment FROM customers WHERE customer_code = ?",
                (data["customer_code"],),
            ).fetchone()
            if not cust:
                raise RepositoryError(
                    f"Không tìm thấy khách hàng '{data['customer_code']}'.", 400
                )

            computed_items = self._compute_items(conn, data["items"])
            seg_snapshot = (
                data.get("customer_segment_snapshot")
                or existing["customer_segment_snapshot"]
                or cust["segment"]
            )

            auto_deduct = self._is_auto_deduct(conn)
            if auto_deduct:
                old_items = conn.execute(
                    "SELECT sku, quantity FROM order_items WHERE order_id = ?",
                    (order_id,),
                ).fetchall()
                for oi in old_items:
                    cur_s = int(
                        conn.execute(
                            "SELECT stock_qty FROM products WHERE sku = ?", (oi["sku"],)
                        ).fetchone()["stock_qty"]
                    )
                    restored = cur_s + int(oi["quantity"])
                    conn.execute(
                        "UPDATE products SET stock_qty = ?, updated_at = ? WHERE sku = ?",
                        (restored, now, oi["sku"]),
                    )
                    conn.execute(
                        """
                        INSERT INTO inventory_logs (sku, change_type, qty_change, stock_after, ref_order_code, note, created_at)
                        VALUES (?, 'HOAN_TRA', ?, ?, ?, 'Hoàn tồn kho khi cập nhật đơn hàng', ?)
                        """,
                        (
                            oi["sku"],
                            int(oi["quantity"]),
                            restored,
                            existing["order_code"],
                            now,
                        ),
                    )

            conn.execute(
                """
                UPDATE orders SET
                    order_date = ?,
                    order_month = ?,
                    customer_code = ?,
                    customer_segment_snapshot = ?,
                    shipping_city = ?,
                    shipping_region = ?,
                    shipping_fee = ?,
                    channel = ?,
                    campaign_name = ?,
                    traffic_source = ?,
                    voucher_code = ?,
                    rating = ?,
                    note = ?
                WHERE id = ?
                """,
                (
                    order_date,
                    order_month,
                    cust["customer_code"],
                    seg_snapshot,
                    data["shipping_city"].strip(),
                    data["shipping_region"],
                    float(data.get("shipping_fee") or 0.0),
                    data["channel"],
                    data.get("campaign_name") or "Không chiến dịch",
                    data["traffic_source"],
                    data.get("voucher_code"),
                    data.get("rating"),
                    data.get("note"),
                    order_id,
                ),
            )
            conn.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
            for it in computed_items:
                conn.execute(
                    """
                    INSERT INTO order_items (
                        order_id, sku, product_name_snapshot, category_snapshot,
                        quantity, unit_sale_price, unit_cost_price,
                        discount_amount, revenue, gross_profit
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        it["sku"],
                        it["product_name_snapshot"],
                        it["category_snapshot"],
                        it["quantity"],
                        it["unit_sale_price"],
                        it["unit_cost_price"],
                        it["discount_amount"],
                        it["revenue"],
                        it["gross_profit"],
                    ),
                )
                if auto_deduct:
                    cur_s = int(
                        conn.execute(
                            "SELECT stock_qty FROM products WHERE sku = ?", (it["sku"],)
                        ).fetchone()["stock_qty"]
                    )
                    new_s = cur_s - it["quantity"]
                    conn.execute(
                        "UPDATE products SET stock_qty = ?, updated_at = ? WHERE sku = ?",
                        (new_s, now, it["sku"]),
                    )
                    conn.execute(
                        """
                        INSERT INTO inventory_logs (sku, change_type, qty_change, stock_after, ref_order_code, note, created_at)
                        VALUES (?, 'BAN_HANG', ?, ?, ?, 'Trừ tồn kho sau cập nhật đơn hàng', ?)
                        """,
                        (
                            it["sku"],
                            -it["quantity"],
                            new_s,
                            existing["order_code"],
                            now,
                        ),
                    )
        return self.get_by_id(order_id)  # type: ignore[return-value]

    def delete(self, order_id: int) -> None:
        now = _now_str()
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id, order_code FROM orders WHERE id = ?", (order_id,)
            ).fetchone()
            if not existing:
                raise RepositoryError("Không tìm thấy đơn hàng.", 404)
            if self._is_auto_deduct(conn):
                items = conn.execute(
                    "SELECT sku, quantity FROM order_items WHERE order_id = ?",
                    (order_id,),
                ).fetchall()
                for it in items:
                    cur_s = int(
                        conn.execute(
                            "SELECT stock_qty FROM products WHERE sku = ?", (it["sku"],)
                        ).fetchone()["stock_qty"]
                    )
                    new_s = cur_s + int(it["quantity"])
                    conn.execute(
                        "UPDATE products SET stock_qty = ?, updated_at = ? WHERE sku = ?",
                        (new_s, now, it["sku"]),
                    )
                    conn.execute(
                        """
                        INSERT INTO inventory_logs (sku, change_type, qty_change, stock_after, ref_order_code, note, created_at)
                        VALUES (?, 'HOAN_TRA', ?, ?, ?, 'Hoàn tồn kho do xóa đơn hàng', ?)
                        """,
                        (
                            it["sku"],
                            int(it["quantity"]),
                            new_s,
                            existing["order_code"],
                            now,
                        ),
                    )
            conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))


class DashboardRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_overview(
        self,
        month: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        channel: str | None = None,
        region: str | None = None,
        category: str | None = None,
        segment: str | None = None,
    ) -> dict[str, Any]:
        where: list[str] = []
        params: list[Any] = []
        if month:
            where.append("o.order_month = ?")
            params.append(month)
        if date_from:
            where.append("o.order_date >= ?")
            params.append(date_from)
        if date_to:
            where.append("o.order_date <= ?")
            params.append(date_to)
        if channel:
            where.append("o.channel = ?")
            params.append(channel)
        if region:
            where.append("o.shipping_region = ?")
            params.append(region)
        if category:
            where.append("oi.category_snapshot = ?")
            params.append(category)
        if segment:
            where.append("o.customer_segment_snapshot = ?")
            params.append(segment)

        where_sql = f"WHERE {' AND '.join(where)}" if where else ""

        with self.db.connection() as conn:
            kpi_row = conn.execute(
                f"""
                SELECT
                    COUNT(DISTINCT o.id) AS order_count,
                    COUNT(DISTINCT o.customer_code) AS active_customers,
                    COALESCE(SUM(oi.quantity), 0) AS total_quantity,
                    COALESCE(SUM(oi.revenue), 0.0) AS total_revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS total_gross_profit,
                    COALESCE(SUM(oi.discount_amount), 0.0) AS total_discount
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                """,
                params,
            ).fetchone()

            rating_row = conn.execute(
                f"""
                SELECT
                    AVG(sub.rating) AS avg_rating,
                    COUNT(sub.rating) AS rated_count
                FROM (
                    SELECT DISTINCT o.id, o.rating
                    FROM orders o
                    JOIN order_items oi ON oi.order_id = o.id
                    {where_sql}
                ) sub
                """,
                params,
            ).fetchone()

            cust_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_customers,
                    SUM(CASE WHEN segment = 'VIP' THEN 1 ELSE 0 END) AS vip_count,
                    SUM(CASE WHEN segment = 'Quay lại' THEN 1 ELSE 0 END) AS returning_count,
                    SUM(CASE WHEN segment = 'Mới' THEN 1 ELSE 0 END) AS new_count
                FROM customers
                """
            ).fetchone()

            monthly = conn.execute(
                f"""
                SELECT
                    o.order_month AS month,
                    COUNT(DISTINCT o.id) AS order_count,
                    COALESCE(SUM(oi.revenue), 0.0) AS revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY o.order_month
                ORDER BY o.order_month ASC
                """,
                params,
            ).fetchall()

            by_channel = conn.execute(
                f"""
                SELECT
                    o.channel,
                    COUNT(DISTINCT o.id) AS order_count,
                    COALESCE(SUM(oi.revenue), 0.0) AS revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY o.channel
                ORDER BY revenue DESC
                """,
                params,
            ).fetchall()

            top_products = conn.execute(
                f"""
                SELECT
                    oi.sku,
                    oi.product_name_snapshot AS name,
                    oi.category_snapshot AS category,
                    SUM(oi.quantity) AS quantity,
                    COALESCE(SUM(oi.revenue), 0.0) AS revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY oi.sku
                ORDER BY revenue DESC
                LIMIT 10
                """,
                params,
            ).fetchall()

            by_category = conn.execute(
                f"""
                SELECT
                    oi.category_snapshot AS category,
                    SUM(oi.quantity) AS quantity,
                    COALESCE(SUM(oi.revenue), 0.0) AS revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY oi.category_snapshot
                ORDER BY revenue DESC
                """,
                params,
            ).fetchall()

            by_region = conn.execute(
                f"""
                SELECT
                    o.shipping_region AS region,
                    COUNT(DISTINCT o.id) AS order_count,
                    COALESCE(SUM(oi.revenue), 0.0) AS revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY o.shipping_region
                ORDER BY revenue DESC
                """,
                params,
            ).fetchall()

            by_segment = conn.execute(
                f"""
                SELECT
                    o.customer_segment_snapshot AS segment,
                    COUNT(DISTINCT o.id) AS order_count,
                    COUNT(DISTINCT o.customer_code) AS customer_count,
                    COALESCE(SUM(oi.revenue), 0.0) AS revenue,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY o.customer_segment_snapshot
                ORDER BY revenue DESC
                """,
                params,
            ).fetchall()

            loss_orders = conn.execute(
                f"""
                SELECT
                    o.id,
                    o.order_code,
                    o.order_date,
                    c.full_name AS customer_name,
                    o.channel,
                    o.campaign_name,
                    COALESCE(SUM(oi.revenue), 0.0) AS revenue,
                    COALESCE(SUM(oi.discount_amount), 0.0) AS discount_amount,
                    COALESCE(SUM(oi.gross_profit), 0.0) AS gross_profit
                FROM orders o
                JOIN customers c ON c.customer_code = o.customer_code
                JOIN order_items oi ON oi.order_id = o.id
                {where_sql}
                GROUP BY o.id
                HAVING COALESCE(SUM(oi.gross_profit), 0.0) < 0
                ORDER BY gross_profit ASC
                LIMIT 20
                """,
                params,
            ).fetchall()

            thresh_row = conn.execute(
                "SELECT value FROM app_settings WHERE key = 'low_stock_threshold'"
            ).fetchone()
            low_stock_threshold = int(thresh_row["value"]) if thresh_row else 10

            low_stock_products = conn.execute(
                """
                SELECT sku, name, category, unit, stock_qty, sale_price
                FROM products
                WHERE is_active = 1 AND stock_qty <= ?
                ORDER BY stock_qty ASC, sku ASC
                LIMIT 20
                """,
                (low_stock_threshold,),
            ).fetchall()

            months = [
                r["order_month"]
                for r in conn.execute(
                    "SELECT DISTINCT order_month FROM orders ORDER BY order_month DESC"
                ).fetchall()
            ]
            channels = [
                r["channel"]
                for r in conn.execute(
                    "SELECT DISTINCT channel FROM orders ORDER BY channel ASC"
                ).fetchall()
            ]
            cities = [
                r["city"]
                for r in conn.execute(
                    """
                    SELECT DISTINCT shipping_city AS city FROM orders
                    UNION
                    SELECT DISTINCT city FROM customers WHERE city IS NOT NULL
                    ORDER BY city ASC
                    """
                ).fetchall()
            ]
            categories = [
                r["category"]
                for r in conn.execute(
                    "SELECT DISTINCT category FROM products ORDER BY category ASC"
                ).fetchall()
            ]

        total_rev = float(kpi_row["total_revenue"] or 0.0)
        total_gp = float(kpi_row["total_gross_profit"] or 0.0)
        order_cnt = int(kpi_row["order_count"] or 0)
        total_cust = int(cust_row["total_customers"] or 0)
        vip_cnt = int(cust_row["vip_count"] or 0)
        ret_cnt = int(cust_row["returning_count"] or 0)

        return {
            "kpi": {
                "total_revenue": round(total_rev, 2),
                "total_gross_profit": round(total_gp, 2),
                "profit_margin_pct": round(total_gp / total_rev * 100.0, 2)
                if total_rev > 0
                else 0.0,
                "order_count": order_cnt,
                "aov": round(total_rev / order_cnt, 2) if order_cnt > 0 else 0.0,
                "total_quantity": int(kpi_row["total_quantity"] or 0),
                "total_discount": round(float(kpi_row["total_discount"] or 0.0), 2),
                "total_customers": total_cust,
                "active_customers": int(kpi_row["active_customers"] or 0),
                "vip_count": vip_cnt,
                "vip_pct": round(vip_cnt / total_cust * 100.0, 2) if total_cust else 0.0,
                "returning_count": ret_cnt,
                "returning_pct": round(ret_cnt / total_cust * 100.0, 2)
                if total_cust
                else 0.0,
                "avg_rating": round(float(rating_row["avg_rating"]), 2)
                if rating_row and rating_row["avg_rating"] is not None
                else None,
                "rated_count": int(rating_row["rated_count"] or 0)
                if rating_row
                else 0,
            },
            "charts": {
                "monthly": [dict(r) for r in monthly],
                "by_channel": [dict(r) for r in by_channel],
                "top_products": [dict(r) for r in top_products],
                "by_category": [dict(r) for r in by_category],
                "by_region": [dict(r) for r in by_region],
                "by_segment": [dict(r) for r in by_segment],
            },
            "alerts": {
                "loss_orders": [dict(r) for r in loss_orders],
                "low_stock_products": [dict(r) for r in low_stock_products],
                "low_stock_threshold": low_stock_threshold,
            },
            "filters": {
                "months": months,
                "channels": channels,
                "cities": cities,
                "categories": categories,
                "regions": ["Bắc", "Trung", "Nam"],
                "segments": ["Mới", "Quay lại", "VIP"],
            },
        }


class UserRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def _safe_select(self) -> str:
        return "id, username, full_name, email, phone, role, is_active, last_login_at, created_at, updated_at"

    def list_users(
        self,
        search: str | None = None,
        role: str | None = None,
        active_only: bool | None = None,
    ) -> dict[str, Any]:
        where: list[str] = []
        params: list[Any] = []
        if search:
            like = f"%{search.strip()}%"
            where.append("(username LIKE ? OR full_name LIKE ? OR email LIKE ? OR phone LIKE ?)")
            params.extend([like, like, like, like])
        if role:
            where.append("role = ?")
            params.append(role)
        if active_only is not None:
            where.append("is_active = ?")
            params.append(1 if active_only else 0)
        where_sql = f"WHERE {' AND '.join(where)}" if where else ""

        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT {self._safe_select()}
                FROM users
                {where_sql}
                ORDER BY CASE role WHEN 'admin' THEN 0 ELSE 1 END, id ASC
                """,
                params,
            ).fetchall()
            stats = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN role = 'admin' THEN 1 ELSE 0 END) AS admin_count,
                    SUM(CASE WHEN role = 'staff' THEN 1 ELSE 0 END) AS staff_count,
                    SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) AS active_count
                FROM users
                """
            ).fetchone()
        return {
            "items": [dict(r) for r in rows],
            "summary": {
                "total": int(stats["total"] or 0),
                "admin_count": int(stats["admin_count"] or 0),
                "staff_count": int(stats["staff_count"] or 0),
                "active_count": int(stats["active_count"] or 0),
                "locked_count": int(stats["total"] or 0) - int(stats["active_count"] or 0),
            },
        }

    def get_by_id(self, user_id: int) -> dict[str, Any] | None:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {self._safe_select()} FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            return _row_to_dict(row)

    def authenticate(self, username: str, password: str) -> dict[str, Any]:
        from app.services.auth import verify_password

        uname = username.strip().lower()
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(username) = ?", (uname,)
            ).fetchone()
            if not row or not verify_password(password, row["password_hash"]):
                raise RepositoryError("Sai tên đăng nhập hoặc mật khẩu.", 401)
            if int(row["is_active"]) != 1:
                raise RepositoryError(
                    "Tài khoản của bạn đã bị khóa. Vui lòng liên hệ Quản trị viên.", 403
                )
            now = _now_str()
            conn.execute(
                "UPDATE users SET last_login_at = ?, updated_at = ? WHERE id = ?",
                (now, now, row["id"]),
            )
            fresh = conn.execute(
                f"SELECT {self._safe_select()} FROM users WHERE id = ?", (row["id"],)
            ).fetchone()
            return dict(fresh)

    def change_own_password(
        self, user_id: int, current_password: str, new_password: str
    ) -> None:
        from app.services.auth import hash_password, verify_password

        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, password_hash FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if not row:
                raise RepositoryError("Không tìm thấy tài khoản.", 404)
            if not verify_password(current_password, row["password_hash"]):
                raise RepositoryError("Mật khẩu hiện tại không chính xác.", 400)
            conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (hash_password(new_password), _now_str(), user_id),
            )

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        from app.services.auth import hash_password

        uname = data["username"].strip().lower()
        email = data.get("email")
        now = _now_str()
        with self.db.transaction() as conn:
            if conn.execute(
                "SELECT 1 FROM users WHERE LOWER(username) = ?", (uname,)
            ).fetchone():
                raise RepositoryError(f"Tên đăng nhập '{uname}' đã tồn tại.", 409)
            if email and conn.execute(
                "SELECT 1 FROM users WHERE LOWER(email) = LOWER(?)", (email,)
            ).fetchone():
                raise RepositoryError(f"Email '{email}' đã được sử dụng.", 409)
            cur = conn.execute(
                """
                INSERT INTO users (username, full_name, email, phone, role, password_hash, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uname,
                    data["full_name"].strip(),
                    email,
                    data.get("phone"),
                    data.get("role") or "staff",
                    hash_password(data["password"]),
                    int(data.get("is_active", 1)),
                    now,
                    now,
                ),
            )
            uid = int(cur.lastrowid)
        return self.get_by_id(uid)  # type: ignore[return-value]

    def update(
        self, user_id: int, data: dict[str, Any], acting_user_id: int
    ) -> dict[str, Any]:
        from app.services.auth import hash_password

        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if not existing:
                raise RepositoryError("Không tìm thấy tài khoản nhân viên.", 404)

            if user_id == acting_user_id:
                if data.get("is_active") == 0:
                    raise RepositoryError("Bạn không thể tự khóa tài khoản của chính mình.", 400)
                if data.get("role") and data["role"] != "admin":
                    raise RepositoryError("Bạn không thể tự hạ quyền Quản trị viên của chính mình.", 400)

            # Prevent removing last active admin
            new_role = data.get("role", existing["role"])
            new_active = data.get("is_active", existing["is_active"])
            if existing["role"] == "admin" and (new_role != "admin" or new_active == 0):
                other_admins = conn.execute(
                    "SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?",
                    (user_id,),
                ).fetchone()[0]
                if other_admins == 0:
                    raise RepositoryError(
                        "Hệ thống cần ít nhất 1 Quản trị viên đang hoạt động.", 400
                    )

            if "email" in data and data["email"]:
                dup = conn.execute(
                    "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?",
                    (data["email"], user_id),
                ).fetchone()
                if dup:
                    raise RepositoryError(f"Email '{data['email']}' đã được sử dụng.", 409)

            updates = []
            params: list[Any] = []
            for f in ("full_name", "role", "email", "phone", "is_active"):
                if f in data and (data[f] is not None or f in ("email", "phone")):
                    updates.append(f"{f} = ?")
                    params.append(data[f])
            if data.get("new_password"):
                updates.append("password_hash = ?")
                params.append(hash_password(data["new_password"]))
            if not updates:
                return self.get_by_id(user_id)  # type: ignore[return-value]
            updates.append("updated_at = ?")
            params.append(_now_str())
            params.append(user_id)
            conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
        return self.get_by_id(user_id)  # type: ignore[return-value]

    def delete(self, user_id: int, acting_user_id: int) -> None:
        if user_id == acting_user_id:
            raise RepositoryError("Không thể tự xóa tài khoản đang đăng nhập.", 400)
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id, role FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if not existing:
                raise RepositoryError("Không tìm thấy tài khoản nhân viên.", 404)
            if existing["role"] == "admin":
                other_admins = conn.execute(
                    "SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?",
                    (user_id,),
                ).fetchone()[0]
                if other_admins == 0:
                    raise RepositoryError(
                        "Không thể xóa Quản trị viên cuối cùng của hệ thống.", 400
                    )
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))

