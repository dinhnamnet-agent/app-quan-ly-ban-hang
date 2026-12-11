from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient

from app.config import DEFAULT_GSHEET_URL
from app.db.database import get_db
from app.main import app
from app.services.import_export import fetch_xlsx_from_url

_CACHED_SOURCE_BYTES: bytes | None = None


def _get_source_xlsx_bytes() -> bytes:
    global _CACHED_SOURCE_BYTES
    if _CACHED_SOURCE_BYTES is not None:
        return _CACHED_SOURCE_BYTES
    tmp_path = Path(tempfile.gettempdir()) / "source_sales_sheet.xlsx"
    if tmp_path.exists() and tmp_path.stat().st_size > 10000:
        _CACHED_SOURCE_BYTES = tmp_path.read_bytes()
    else:
        _CACHED_SOURCE_BYTES = fetch_xlsx_from_url(DEFAULT_GSHEET_URL)
        tmp_path.write_bytes(_CACHED_SOURCE_BYTES)
    return _CACHED_SOURCE_BYTES


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_sales.db"
    monkeypatch.setenv("SALES_APP_DB_PATH", str(db_file))
    db = get_db()
    db.init_db()
    with TestClient(app) as tc:
        login_res = tc.post(
            "/api/auth/login", json={"username": "admin", "password": "admin123"}
        )
        assert login_res.status_code == 200
        yield tc


@pytest.fixture()
def anon_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_sales_auth.db"
    monkeypatch.setenv("SALES_APP_DB_PATH", str(db_file))
    db = get_db()
    db.init_db()
    with TestClient(app) as tc:
        yield tc


def test_schema_pragmas_views_and_seed_campaigns(client: TestClient):
    res = client.get("/api/system/health")
    assert res.status_code == 200
    body = res.json()
    assert body["foreign_keys"] == 1
    assert body["journal_mode"].lower() == "wal"
    assert body["counts"]["campaigns"] == 8

    # Verify exact 8 seeded campaign-voucher pairs
    camp_res = client.get("/api/campaigns")
    assert camp_res.status_code == 200
    pairs = {c["campaign_name"]: c["voucher_code"] for c in camp_res.json()["items"]}
    assert pairs == {
        "Không chiến dịch": None,
        "Black Friday": "BF2025",
        "Brand Awareness": "WELCOME",
        "Flash Sale cuối tuần": "WEEKEND15",
        "Sale 11.11": "DOUBLE11",
        "Sale 12.12": "DOUBLE12",
        "Sinh nhật shop": "BIRTHDAY",
        "Tết 2026 Sale": "TET2026",
    }

    # Verify v_order_flat has exact 23 columns
    with get_db().connection() as conn:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(v_order_flat)").fetchall()]
        assert len(cols) == 23
        v_cust = [r[1] for r in conn.execute("PRAGMA table_info(v_customer_performance)").fetchall()]
        for expected in (
            "order_count",
            "total_quantity",
            "total_revenue",
            "total_gross_profit",
            "avg_order_value",
            "last_order_date",
            "avg_rating",
        ):
            assert expected in v_cust


def test_import_source_google_sheet_dedup_kpi_and_formulas(client: TestClient):
    raw = _get_source_xlsx_bytes()

    # Step 1: Dry-Run Preview
    prev_res = client.post(
        "/api/system/import/preview-xlsx",
        files={
            "file": (
                "source.xlsx",
                raw,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert prev_res.status_code == 200
    prev = prev_res.json()
    s = prev["summary"]
    assert s["products_total"] == 20
    assert s["customers_total"] == 179
    assert s["orders_valid_rows"] == 500
    assert s["orders_duplicate_in_file"] == 1
    assert s["orders_loss_warnings"] == 2
    assert s["errors_count"] == 0

    # Must detect exact duplicate DH260300498
    assert len(prev["duplicates"]) == 1
    assert prev["duplicates"][0]["order_code"] == "DH260300498"

    # Must detect 2 negative gross profit orders
    loss_codes = {w["order_code"] for w in prev["loss_warnings"]}
    assert loss_codes == {"DH260300237", "DH251100281"}

    # Step 2: Commit Import (skip duplicate)
    commit_res = client.post(
        "/api/system/import/commit",
        json={"preview_id": prev["preview_id"], "duplicate_mode": "skip"},
    )
    assert commit_res.status_code == 200
    c_body = commit_res.json()
    assert c_body["products_upserted"] == 20
    assert c_body["customers_upserted"] == 179
    assert c_body["orders_inserted"] == 500
    assert c_body["order_items_inserted"] == 500
    assert c_body["duplicates_skipped"] == 1

    # Step 3: Verify Customer KPI (179 KH, 14 VIP, 57 Quay lại, 500 đơn)
    # Note: Source sheet SUMIF summed duplicate DH260300498 twice (714,011,739 đ);
    # deduplicated 500 unique orders equal 714,011,739 - 1,190,000 = 712,821,739 đ.
    cust_res = client.get("/api/customers?page=1&page_size=25")
    assert cust_res.status_code == 200
    kpi = cust_res.json()["kpi"]
    assert kpi["total_customers"] == 179
    assert kpi["vip_count"] == 14
    assert kpi["returning_count"] == 57
    assert kpi["new_count"] == 108
    assert kpi["total_orders"] == 500
    assert abs(kpi["total_revenue"] - 712821739.0) < 1.0

    # Step 4: Verify every order item formula and Quy Nhơn shipping city preserved
    with get_db().connection() as conn:
        mismatches = conn.execute(
            """
            SELECT COUNT(*) FROM order_items
            WHERE ABS(revenue - (quantity * unit_sale_price - discount_amount)) > 0.01
               OR ABS(gross_profit - (revenue - quantity * unit_cost_price)) > 0.01
            """
        ).fetchone()[0]
        assert mismatches == 0

        qn = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE shipping_city = 'Quy Nhơn'"
        ).fetchone()[0]
        assert qn > 0

    # Step 5: Re-importing same file should detect all 500 already in DB
    prev2 = client.post(
        "/api/system/import/preview-xlsx",
        files={"file": ("source.xlsx", raw, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    ).json()
    assert prev2["summary"]["orders_valid_rows"] == 0
    assert prev2["summary"]["orders_already_in_db"] == 500
    assert prev2["summary"]["orders_duplicate_in_file"] == 1


def test_crud_business_rules_snapshots_and_fk_locks(client: TestClient):
    # 1. Create Product
    p_res = client.post(
        "/api/products",
        json={
            "sku": "SP901",
            "name": "Bàn phím cơ Keychron K2",
            "category": "Điện tử",
            "unit": "Cái",
            "cost_price": 1200000,
            "sale_price": 2000000,
            "stock_qty": 20,
        },
    )
    assert p_res.status_code == 201
    assert p_res.json()["margin_pct"] == 40.0

    # Adjust stock & check inventory logs
    adj = client.post(
        "/api/products/SP901/adjust-stock",
        json={"change_type": "NHAP_KHO", "qty_change": 15, "note": "Nhập thêm"},
    )
    assert adj.status_code == 200
    assert adj.json()["stock_qty"] == 35
    logs = client.get("/api/products/inventory/logs?sku=SP901").json()["items"]
    assert len(logs) == 2

    # 2. Create Customer (auto code KH-0001) & duplicate phone/email validation
    c1 = client.post(
        "/api/customers",
        json={
            "full_name": "Nguyễn Văn A",
            "phone": "0909111222",
            "email": "vana@example.com",
            "gender": "Nam",
            "segment": "VIP",
            "city": "Hà Nội",
            "region": "Bắc",
            "address": "123 Kim Mã",
        },
    )
    assert c1.status_code == 201
    c1_code = c1.json()["customer_code"]
    assert c1_code == "KH-0001"

    dup_phone = client.post(
        "/api/customers",
        json={"full_name": "Trùng SĐT", "phone": "0909111222", "segment": "Mới"},
    )
    assert dup_phone.status_code == 409

    # 3. Enable auto_deduct_stock and create multi-item order (including negative profit test)
    client.put("/api/system/settings", json={"auto_deduct_stock": True})
    o_res = client.post(
        "/api/orders",
        json={
            "order_date": "2026-04-05",
            "customer_code": c1_code,
            "shipping_city": "Quy Nhơn",
            "shipping_region": "Trung",
            "shipping_fee": 30000,
            "channel": "Shopee",
            "campaign_name": "Black Friday",
            "traffic_source": "Ads Meta",
            "voucher_code": "BF2025",
            "rating": 5,
            "items": [
                {"sku": "SP901", "quantity": 2, "discount_amount": 1800000}
            ],
        },
    )
    assert o_res.status_code == 201
    order = o_res.json()
    assert order["order_code"].startswith("DH2604")
    assert order["order_month"] == "2026-04"
    # Revenue = 2 * 2,000,000 - 1,800,000 = 2,200,000
    # Gross Profit = 2,200,000 - 2 * 1,200,000 = -200,000 (loss!)
    assert order["total_revenue"] == 2200000.0
    assert order["total_gross_profit"] == -200000.0
    assert order["is_loss"] is True

    # Stock auto deducted: 35 - 2 = 33
    assert client.get("/api/products/SP901").json()["stock_qty"] == 33

    # 4. Snapshot preservation: change product price & customer city -> old order MUST remain unchanged
    client.put("/api/products/SP901", json={"sale_price": 2500000, "cost_price": 1500000})
    client.put(f"/api/customers/{c1_code}", json={"city": "TP.HCM", "region": "Nam", "segment": "Mới"})
    old_order = client.get(f"/api/orders/{order['id']}").json()
    assert old_order["shipping_city"] == "Quy Nhơn"
    assert old_order["customer_segment_snapshot"] == "VIP"
    assert old_order["total_revenue"] == 2200000.0
    assert old_order["total_gross_profit"] == -200000.0

    # 5. Foreign key hard-delete locks
    assert client.delete("/api/products/SP901").status_code == 409
    assert client.delete(f"/api/customers/{c1_code}").status_code == 409

    # 6. Customer 360 profile
    p360 = client.get(f"/api/customers/{c1_code}/profile360")
    assert p360.status_code == 200
    assert len(p360.json()["orders"]) == 1

    # 7. Dashboard & Marketing Analytics HTTP 200
    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    assert len(dash.json()["alerts"]["loss_orders"]) == 1

    mkt = client.get("/api/campaigns/analytics")
    assert mkt.status_code == 200
    assert len(mkt.json()["by_campaign"]) == 1

    # 8. Campaign CRUD
    camp = client.post(
        "/api/campaigns",
        json={"campaign_name": "Summer 2026", "voucher_code": "SUM26"},
    )
    assert camp.status_code == 201
    camp_id = camp.json()["id"]
    assert client.put(f"/api/campaigns/{camp_id}", json={"is_active": 0}).status_code == 200
    assert client.delete(f"/api/campaigns/{camp_id}").status_code == 200


def test_export_xlsx_csv_and_backup_restore(client: TestClient):
    raw = _get_source_xlsx_bytes()
    prev = client.post(
        "/api/system/import/preview-xlsx",
        files={"file": ("source.xlsx", raw, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    ).json()
    client.post(
        "/api/system/import/commit",
        json={"preview_id": prev["preview_id"], "duplicate_mode": "skip"},
    )

    # Export XLSX (3 sheets, 23 cols in Đơn hàng)
    xlsx_res = client.get("/api/system/export/xlsx")
    assert xlsx_res.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_res.content))
    assert wb.sheetnames == ["Đơn hàng", "Danh mục sản phẩm", "Khách hàng"]
    assert wb["Đơn hàng"].max_column == 23
    assert wb["Đơn hàng"].max_row == 501  # 1 header + 500 orders

    # Export CSV (utf-8-sig BOM)
    for ent in ("orders", "products", "customers"):
        csv_res = client.get(f"/api/system/export/csv?entity={ent}")
        assert csv_res.status_code == 200
        assert csv_res.content.startswith(b"\xef\xbb\xbf")

    # Backup & Restore
    bak_res = client.get("/api/system/backup")
    assert bak_res.status_code == 200
    assert bak_res.content.startswith(b"SQLite format 3\x00")

    rest_res = client.post(
        "/api/system/restore",
        files={"file": ("backup.db", bak_res.content, "application/octet-stream")},
    )
    assert rest_res.status_code == 200
    assert rest_res.json()["status"] == "restored"
    assert rest_res.json()["health"]["counts"]["orders"] == 500


def test_quick_order_inline_new_customer_auto_codes_and_percent_discount(client: TestClient):
    # Seed 1 product
    client.post(
        "/api/products",
        json={
            "sku": "SP100",
            "name": "Tai nghe Sony",
            "category": "Điện tử",
            "unit": "Cái",
            "cost_price": 800000,
            "sale_price": 1500000,
            "stock_qty": 10,
        },
    )

    # Order 1: inline new customer, no order_code, no region, 15% discount, locked catalog price
    r1 = client.post(
        "/api/orders",
        json={
            "shipping_city": "Đà Nẵng",
            "new_customer": {
                "full_name": "Phạm Minh Tuấn",
                "phone": "0911222333",
                "address": "25 Bạch Đằng, Hải Châu",
                "city": "Đà Nẵng",
            },
            "items": [{"sku": "SP100", "quantity": 2, "discount_percent": 15}],
        },
    )
    assert r1.status_code == 201
    o1 = r1.json()
    assert o1["customer_code"] == "KH-0001"
    assert o1["order_code"].startswith("DH")
    assert o1["shipping_region"] == "Trung"
    # 2 * 1,500,000 = 3,000,000; 15% discount = 450,000; revenue = 2,550,000; profit = 2,550,000 - 1,600,000 = 950,000
    assert o1["total_discount"] == 450000.0
    assert o1["total_revenue"] == 2550000.0
    assert o1["total_gross_profit"] == 950000.0

    # Verify customer created in CRM
    c_res = client.get("/api/customers/KH-0001")
    assert c_res.status_code == 200
    assert c_res.json()["full_name"] == "Phạm Minh Tuấn"
    assert c_res.json()["address"] == "25 Bạch Đằng, Hải Châu"

    # Order 2: reuse existing customer with 25% discount -> must auto-generate a different order_code
    r2 = client.post(
        "/api/orders",
        json={
            "customer_code": "KH-0001",
            "shipping_city": "TP.HCM",
            "items": [{"sku": "SP100", "quantity": 1, "discount_percent": 25}],
        },
    )
    assert r2.status_code == 201
    o2 = r2.json()
    assert o2["order_code"] != o1["order_code"]
    assert o2["total_discount"] == 375000.0
    assert o2["total_revenue"] == 1125000.0


def test_auth_login_rbac_and_employee_user_management(anon_client: TestClient):
    # 1. Unauthenticated requests blocked with 401 (except /api/auth/me and /api/system/health)
    assert anon_client.get("/api/auth/me").json()["authenticated"] is False
    assert anon_client.get("/api/system/health").status_code == 200
    assert anon_client.get("/api/dashboard").status_code == 401
    assert anon_client.get("/api/orders").status_code == 401
    assert anon_client.get("/api/users").status_code == 401

    # 2. Wrong credentials -> 401
    bad = anon_client.post(
        "/api/auth/login", json={"username": "admin", "password": "wrong"}
    )
    assert bad.status_code == 401

    # 3. Admin login succeeds & lists default seeded users
    ok = anon_client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["role"] == "admin"
    admin_id = ok.json()["user"]["id"]

    u_list = anon_client.get("/api/users")
    assert u_list.status_code == 200
    assert u_list.json()["summary"]["total"] == 2

    # 4. Admin creates new staff employee account
    new_u = anon_client.post(
        "/api/users",
        json={
            "username": "nv_hoang",
            "full_name": "Nguyễn Văn Hoàng",
            "password": "secret123",
            "role": "staff",
            "phone": "0909888777",
            "email": "hoang@shop.vn",
        },
    )
    assert new_u.status_code == 201
    emp_id = new_u.json()["id"]

    # Duplicate username blocked (409)
    dup_u = anon_client.post(
        "/api/users",
        json={
            "username": "nv_hoang",
            "full_name": "Trùng",
            "password": "secret123",
            "role": "staff",
        },
    )
    assert dup_u.status_code == 409

    # Admin cannot self-delete or self-lock
    assert anon_client.delete(f"/api/users/{admin_id}").status_code == 400
    assert anon_client.put(f"/api/users/{admin_id}", json={"is_active": 0}).status_code == 400

    # 5. Logout admin -> login as new employee
    anon_client.post("/api/auth/logout")
    assert anon_client.get("/api/dashboard").status_code == 401

    emp_login = anon_client.post(
        "/api/auth/login", json={"username": "nv_hoang", "password": "secret123"}
    )
    assert emp_login.status_code == 200
    assert emp_login.json()["user"]["role"] == "staff"

    # Employee can use Dashboard/Orders, but CANNOT access Admin /api/users or /api/system data ops (403)
    assert anon_client.get("/api/dashboard").status_code == 200
    assert anon_client.get("/api/orders").status_code == 200
    assert anon_client.get("/api/users").status_code == 403
    assert anon_client.get("/api/system/backup").status_code == 403
    assert anon_client.get("/api/system/export/xlsx").status_code == 403
    assert anon_client.get("/api/system/export/csv?entity=orders").status_code == 403

    # Employee changes own password
    cp = anon_client.post(
        "/api/auth/change-password",
        json={"current_password": "secret123", "new_password": "newpass456"},
    )
    assert cp.status_code == 200
    anon_client.post("/api/auth/logout")
    assert anon_client.post(
        "/api/auth/login", json={"username": "nv_hoang", "password": "secret123"}
    ).status_code == 401
    assert anon_client.post(
        "/api/auth/login", json={"username": "nv_hoang", "password": "newpass456"}
    ).status_code == 200

    # 6. Admin locks employee -> login blocked (403), then deletes employee
    anon_client.post("/api/auth/logout")
    anon_client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert anon_client.put(f"/api/users/{emp_id}", json={"is_active": 0}).status_code == 200
    anon_client.post("/api/auth/logout")
    assert anon_client.post(
        "/api/auth/login", json={"username": "nv_hoang", "password": "newpass456"}
    ).status_code == 403

    anon_client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert anon_client.delete(f"/api/users/{emp_id}").status_code == 200


