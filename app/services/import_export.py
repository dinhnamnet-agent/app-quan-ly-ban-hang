from __future__ import annotations

import csv
import io
import re
import time
import urllib.request
import uuid
from datetime import date, datetime
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from app.config import ALLOWED_GENDERS, ALLOWED_REGIONS, ALLOWED_SEGMENTS, CITY_REGION_MAP
from app.db.database import DatabaseManager
from app.db.repositories import RepositoryError

_PREVIEW_CACHE: dict[str, dict[str, Any]] = {}
_PREVIEW_TTL_SECONDS = 1800


def _cleanup_cache() -> None:
    now = time.time()
    expired = [
        k for k, v in _PREVIEW_CACHE.items() if now - v["created_at"] > _PREVIEW_TTL_SECONDS
    ]
    for k in expired:
        _PREVIEW_CACHE.pop(k, None)


def convert_gsheet_url_to_xlsx(url: str) -> str:
    url = url.strip()
    m = re.search(r"docs\.google\.com/spreadsheets/d/([a-zA-Z0-9_-]+)", url)
    if m:
        sheet_id = m.group(1)
        return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"
    if url.startswith("http://") or url.startswith("https://"):
        return url
    raise RepositoryError(
        "URL không hợp lệ. Vui lòng dán đường dẫn Google Sheets (https://docs.google.com/spreadsheets/d/...).",
        400,
    )


def fetch_xlsx_from_url(url: str, timeout: int = 30) -> bytes:
    export_url = convert_gsheet_url_to_xlsx(url)
    req = urllib.request.Request(
        export_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SalesAppLocal/1.0"
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = resp.read()
    except Exception as exc:
        raise RepositoryError(
            f"Không thể tải dữ liệu từ Google Sheets ({exc}). Kiểm tra kết nối mạng hoặc quyền chia sẻ công khai của file.",
            400,
        ) from exc
    if not content or len(content) < 200 or not content[:2] == b"PK":
        raise RepositoryError(
            "Dữ liệu tải về không phải file Excel (.xlsx) hợp lệ. Hãy đảm bảo Google Sheets đã bật quyền 'Bất kỳ ai có đường liên kết đều có thể xem'.",
            400,
        )
    return content


def _str_val(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _num_val(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", "").replace("₫", "").replace("đ", "").strip()
    if not s:
        return default
    return float(s)


def _int_val(val: Any, default: int | None = None) -> int | None:
    if val is None or val == "":
        return default
    if isinstance(val, bool):
        return int(val)
    if isinstance(val, (int, float)):
        return int(round(val))
    s = str(val).strip().replace(",", "")
    if not s:
        return default
    return int(round(float(s)))


def _parse_date(val: Any) -> str | None:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, date):
        return val.strftime("%Y-%m-%d")
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _find_header_row(ws: Any, required_keywords: list[str], max_scan: int = 20) -> tuple[int, dict[str, int]]:
    for r in range(1, min(max_scan, ws.max_row) + 1):
        col_map: dict[str, int] = {}
        for c in range(1, ws.max_column + 1):
            v = ws.cell(r, c).value
            if v is not None:
                key = str(v).strip()
                if key and key not in col_map:
                    col_map[key] = c
        if all(kw in col_map for kw in required_keywords):
            return r, col_map
    return -1, {}


def _resolve_sheet(wb: openpyxl.Workbook, candidates: list[str]) -> Any | None:
    for name in candidates:
        if name in wb.sheetnames:
            return wb[name]
    lower_map = {n.strip().lower(): n for n in wb.sheetnames}
    for name in candidates:
        if name.strip().lower() in lower_map:
            return wb[lower_map[name.strip().lower()]]
    return None


def parse_xlsx_for_preview(
    db: DatabaseManager, file_bytes: bytes, filename: str = "import.xlsx"
) -> dict[str, Any]:
    _cleanup_cache()
    try:
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
    except Exception as exc:
        raise RepositoryError(f"Không thể đọc file Excel '{filename}': {exc}", 400) from exc

    with db.connection() as conn:
        existing_skus = {
            r["sku"] for r in conn.execute("SELECT sku FROM products").fetchall()
        }
        existing_customers = {
            r["customer_code"]
            for r in conn.execute("SELECT customer_code FROM customers").fetchall()
        }
        existing_orders = {
            r["order_code"]
            for r in conn.execute("SELECT order_code FROM orders").fetchall()
        }

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    parsed_products: list[dict[str, Any]] = []
    seen_skus_file: set[str] = set()
    ws_prod = _resolve_sheet(wb, ["Danh mục sản phẩm", "Sản phẩm", "Products"])
    if ws_prod is not None:
        h_row, cmap = _find_header_row(ws_prod, ["Mã SKU", "Tên sản phẩm"])
        if h_row == -1:
            errors.append(
                {
                    "sheet": "Danh mục sản phẩm",
                    "row": 1,
                    "message": "Không tìm thấy dòng tiêu đề chứa 'Mã SKU' và 'Tên sản phẩm'.",
                }
            )
        else:
            for r in range(h_row + 1, ws_prod.max_row + 1):
                sku = _str_val(ws_prod.cell(r, cmap["Mã SKU"]).value)
                name = _str_val(ws_prod.cell(r, cmap["Tên sản phẩm"]).value)
                if not sku and not name:
                    continue
                if not sku or not name:
                    errors.append(
                        {
                            "sheet": "Danh mục sản phẩm",
                            "row": r,
                            "message": "Thiếu Mã SKU hoặc Tên sản phẩm.",
                        }
                    )
                    continue
                sku = sku.upper()
                if sku in seen_skus_file:
                    warnings.append(
                        {
                            "sheet": "Danh mục sản phẩm",
                            "row": r,
                            "code": sku,
                            "type": "DUPLICATE_SKU",
                            "message": f"SKU '{sku}' xuất hiện trùng trong sheet sản phẩm (bỏ qua dòng sau).",
                        }
                    )
                    continue
                seen_skus_file.add(sku)
                try:
                    cost_price = _num_val(
                        ws_prod.cell(r, cmap.get("Giá vốn", 0)).value if cmap.get("Giá vốn") else 0
                    )
                    sale_price = _num_val(
                        ws_prod.cell(r, cmap.get("Giá bán", 0)).value if cmap.get("Giá bán") else 0
                    )
                    stock_qty = _int_val(
                        ws_prod.cell(r, cmap.get("Tồn kho", 0)).value if cmap.get("Tồn kho") else 0,
                        0,
                    ) or 0
                except ValueError as exc:
                    errors.append(
                        {
                            "sheet": "Danh mục sản phẩm",
                            "row": r,
                            "message": f"Giá/Tồn kho không hợp lệ ở SKU {sku}: {exc}",
                        }
                    )
                    continue
                parsed_products.append(
                    {
                        "sku": sku,
                        "name": name,
                        "category": _str_val(
                            ws_prod.cell(r, cmap["Ngành hàng"]).value
                            if "Ngành hàng" in cmap
                            else "Khác"
                        )
                        or "Khác",
                        "unit": _str_val(
                            ws_prod.cell(r, cmap["Đơn vị"]).value
                            if "Đơn vị" in cmap
                            else "Cái"
                        )
                        or "Cái",
                        "cost_price": max(0.0, cost_price),
                        "sale_price": max(0.0, sale_price),
                        "stock_qty": max(0, stock_qty),
                        "is_existing": sku in existing_skus,
                    }
                )

    parsed_customers: list[dict[str, Any]] = []
    seen_cust_file: set[str] = set()
    ws_cust = _resolve_sheet(wb, ["Khách hàng", "Customers"])
    if ws_cust is not None:
        h_row, cmap = _find_header_row(ws_cust, ["Mã khách", "Họ và tên"])
        if h_row == -1:
            errors.append(
                {
                    "sheet": "Khách hàng",
                    "row": 1,
                    "message": "Không tìm thấy dòng tiêu đề chứa 'Mã khách' và 'Họ và tên'.",
                }
            )
        else:
            for r in range(h_row + 1, ws_cust.max_row + 1):
                code = _str_val(ws_cust.cell(r, cmap["Mã khách"]).value)
                full_name = _str_val(ws_cust.cell(r, cmap["Họ và tên"]).value)
                if not code or not full_name:
                    continue
                code = code.upper()
                if code in seen_cust_file:
                    warnings.append(
                        {
                            "sheet": "Khách hàng",
                            "row": r,
                            "code": code,
                            "type": "DUPLICATE_CUSTOMER",
                            "message": f"Mã khách '{code}' bị lặp trong file (bỏ qua dòng sau).",
                        }
                    )
                    continue
                seen_cust_file.add(code)
                gender = _str_val(
                    ws_cust.cell(r, cmap["Giới tính"]).value if "Giới tính" in cmap else None
                )
                if gender not in ALLOWED_GENDERS:
                    gender = None
                segment = (
                    _str_val(
                        ws_cust.cell(r, cmap["Phân khúc"]).value if "Phân khúc" in cmap else "Mới"
                    )
                    or "Mới"
                )
                if segment not in ALLOWED_SEGMENTS:
                    segment = "Mới"
                city = _str_val(
                    ws_cust.cell(r, cmap["Thành phố"]).value if "Thành phố" in cmap else None
                )
                region = _str_val(
                    ws_cust.cell(r, cmap["Khu vực"]).value if "Khu vực" in cmap else None
                )
                if region not in ALLOWED_REGIONS:
                    region = CITY_REGION_MAP.get(city or "", None)
                parsed_customers.append(
                    {
                        "customer_code": code,
                        "full_name": full_name,
                        "phone": _str_val(
                            ws_cust.cell(r, cmap["Số điện thoại"]).value
                            if "Số điện thoại" in cmap
                            else None
                        ),
                        "email": _str_val(
                            ws_cust.cell(r, cmap["Email"]).value if "Email" in cmap else None
                        ),
                        "gender": gender,
                        "segment": segment,
                        "city": city,
                        "region": region,
                        "address": _str_val(
                            ws_cust.cell(r, cmap["Địa chỉ"]).value if "Địa chỉ" in cmap else None
                        ),
                        "is_existing": code in existing_customers,
                    }
                )

    all_known_skus = existing_skus | seen_skus_file
    all_known_custs = existing_customers | seen_cust_file
    prod_lookup = {p["sku"]: p for p in parsed_products}

    valid_order_rows: list[dict[str, Any]] = []
    duplicate_order_rows: list[dict[str, Any]] = []
    already_in_db_rows: list[dict[str, Any]] = []
    loss_order_warnings: list[dict[str, Any]] = []
    seen_exact_fingerprints: dict[tuple[Any, ...], int] = {}

    ws_ord = _resolve_sheet(wb, ["Đơn hàng", "Orders"])
    if ws_ord is not None:
        h_row, cmap = _find_header_row(ws_ord, ["Mã đơn hàng", "Ngày đặt", "Mã khách", "Mã sản phẩm"])
        if h_row == -1:
            errors.append(
                {
                    "sheet": "Đơn hàng",
                    "row": 1,
                    "message": "Không tìm thấy tiêu đề chuẩn ('Mã đơn hàng', 'Ngày đặt', 'Mã khách', 'Mã sản phẩm').",
                }
            )
        else:
            for r in range(h_row + 1, ws_ord.max_row + 1):
                order_code = _str_val(ws_ord.cell(r, cmap["Mã đơn hàng"]).value)
                if not order_code:
                    continue
                order_code = order_code.upper()
                order_date = _parse_date(ws_ord.cell(r, cmap["Ngày đặt"]).value)
                if not order_date:
                    errors.append(
                        {
                            "sheet": "Đơn hàng",
                            "row": r,
                            "code": order_code,
                            "message": f"Đơn {order_code}: Ngày đặt không hợp lệ.",
                        }
                    )
                    continue
                order_month = order_date[:7]
                customer_code = _str_val(ws_ord.cell(r, cmap["Mã khách"]).value)
                sku = _str_val(ws_ord.cell(r, cmap["Mã sản phẩm"]).value)
                if not customer_code or not sku:
                    errors.append(
                        {
                            "sheet": "Đơn hàng",
                            "row": r,
                            "code": order_code,
                            "message": f"Đơn {order_code}: Thiếu Mã khách hoặc Mã sản phẩm.",
                        }
                    )
                    continue
                customer_code = customer_code.upper()
                sku = sku.upper()
                if customer_code not in all_known_custs:
                    errors.append(
                        {
                            "sheet": "Đơn hàng",
                            "row": r,
                            "code": order_code,
                            "message": f"Đơn {order_code}: Mã khách '{customer_code}' không tồn tại.",
                        }
                    )
                    continue
                if sku not in all_known_skus:
                    errors.append(
                        {
                            "sheet": "Đơn hàng",
                            "row": r,
                            "code": order_code,
                            "message": f"Đơn {order_code}: Mã SKU '{sku}' không tồn tại.",
                        }
                    )
                    continue

                try:
                    quantity = _int_val(ws_ord.cell(r, cmap["Số lượng"]).value, 0) or 0
                    unit_sale_price = _num_val(ws_ord.cell(r, cmap["Giá bán"]).value)
                    unit_cost_price = _num_val(ws_ord.cell(r, cmap["Giá vốn"]).value)
                    discount_amount = _num_val(
                        ws_ord.cell(r, cmap["Giảm giá"]).value if "Giảm giá" in cmap else 0
                    )
                    shipping_fee = _num_val(
                        ws_ord.cell(r, cmap["Phí vận chuyển"]).value
                        if "Phí vận chuyển" in cmap
                        else 0
                    )
                    rating = _int_val(
                        ws_ord.cell(r, cmap["Đánh giá sao"]).value
                        if "Đánh giá sao" in cmap
                        else None,
                        None,
                    )
                except ValueError as exc:
                    errors.append(
                        {
                            "sheet": "Đơn hàng",
                            "row": r,
                            "code": order_code,
                            "message": f"Đơn {order_code}: Lỗi định dạng số ({exc}).",
                        }
                    )
                    continue

                if quantity <= 0:
                    errors.append(
                        {
                            "sheet": "Đơn hàng",
                            "row": r,
                            "code": order_code,
                            "message": f"Đơn {order_code}: Số lượng phải > 0.",
                        }
                    )
                    continue
                if rating is not None and not (1 <= rating <= 5):
                    rating = None

                shipping_city = (
                    _str_val(
                        ws_ord.cell(r, cmap["Thành phố"]).value if "Thành phố" in cmap else "TP.HCM"
                    )
                    or "TP.HCM"
                )
                shipping_region = _str_val(
                    ws_ord.cell(r, cmap["Khu vực"]).value if "Khu vực" in cmap else None
                )
                if shipping_region not in ALLOWED_REGIONS:
                    shipping_region = CITY_REGION_MAP.get(shipping_city, "Nam")

                channel = (
                    _str_val(
                        ws_ord.cell(r, cmap["Kênh bán"]).value if "Kênh bán" in cmap else "Website"
                    )
                    or "Website"
                )
                campaign_name = (
                    _str_val(
                        ws_ord.cell(r, cmap["Chiến dịch"]).value
                        if "Chiến dịch" in cmap
                        else "Không chiến dịch"
                    )
                    or "Không chiến dịch"
                )
                traffic_source = (
                    _str_val(
                        ws_ord.cell(r, cmap["Nguồn traffic"]).value
                        if "Nguồn traffic" in cmap
                        else "Direct"
                    )
                    or "Direct"
                )
                voucher_code = _str_val(
                    ws_ord.cell(r, cmap["Mã voucher"]).value if "Mã voucher" in cmap else None
                )
                seg_snap = (
                    _str_val(
                        ws_ord.cell(r, cmap["Phân khúc khách"]).value
                        if "Phân khúc khách" in cmap
                        else "Mới"
                    )
                    or "Mới"
                )
                prod_name_snap = (
                    _str_val(
                        ws_ord.cell(r, cmap["Tên sản phẩm"]).value
                        if "Tên sản phẩm" in cmap
                        else None
                    )
                    or (prod_lookup[sku]["name"] if sku in prod_lookup else sku)
                )
                cat_snap = (
                    _str_val(
                        ws_ord.cell(r, cmap["Ngành hàng"]).value if "Ngành hàng" in cmap else None
                    )
                    or (prod_lookup[sku]["category"] if sku in prod_lookup else "Khác")
                )

                revenue = round(quantity * unit_sale_price - discount_amount, 2)
                gross_profit = round(revenue - quantity * unit_cost_price, 2)

                record = {
                    "row": r,
                    "order_code": order_code,
                    "order_date": order_date,
                    "order_month": order_month,
                    "customer_code": customer_code,
                    "customer_segment_snapshot": seg_snap,
                    "shipping_city": shipping_city,
                    "shipping_region": shipping_region,
                    "shipping_fee": shipping_fee,
                    "channel": channel,
                    "campaign_name": campaign_name,
                    "traffic_source": traffic_source,
                    "voucher_code": voucher_code,
                    "rating": rating,
                    "sku": sku,
                    "product_name_snapshot": prod_name_snap,
                    "category_snapshot": cat_snap,
                    "quantity": quantity,
                    "unit_sale_price": unit_sale_price,
                    "unit_cost_price": unit_cost_price,
                    "discount_amount": discount_amount,
                    "revenue": revenue,
                    "gross_profit": gross_profit,
                }

                fingerprint = (
                    order_code,
                    order_date,
                    customer_code,
                    seg_snap,
                    shipping_city,
                    shipping_region,
                    shipping_fee,
                    channel,
                    campaign_name,
                    traffic_source,
                    voucher_code,
                    rating,
                    sku,
                    quantity,
                    unit_sale_price,
                    unit_cost_price,
                    discount_amount,
                )

                if fingerprint in seen_exact_fingerprints:
                    first_row = seen_exact_fingerprints[fingerprint]
                    duplicate_order_rows.append(
                        {
                            **record,
                            "first_row": first_row,
                            "reason": f"Trùng hoàn toàn với dòng {first_row} (mã {order_code}).",
                        }
                    )
                    continue

                seen_exact_fingerprints[fingerprint] = r

                if order_code in existing_orders:
                    already_in_db_rows.append(
                        {
                            "row": r,
                            "order_code": order_code,
                            "order_date": order_date,
                            "customer_code": customer_code,
                            "revenue": revenue,
                            "reason": f"Mã đơn {order_code} đã tồn tại trong CSDL SQLite.",
                        }
                    )
                    continue

                valid_order_rows.append(record)

                if gross_profit < 0:
                    loss_order_warnings.append(
                        {
                            "row": r,
                            "order_code": order_code,
                            "order_date": order_date,
                            "revenue": revenue,
                            "gross_profit": gross_profit,
                            "discount_amount": discount_amount,
                            "message": f"Đơn {order_code} có lợi nhuận gộp âm ({gross_profit:,.0f} đ).",
                        }
                    )

    preview_id = uuid.uuid4().hex
    parsed_payload = {
        "filename": filename,
        "sheets_found": wb.sheetnames,
        "products": parsed_products,
        "customers": parsed_customers,
        "valid_order_rows": valid_order_rows,
        "duplicate_order_rows": duplicate_order_rows,
        "already_in_db_rows": already_in_db_rows,
        "loss_order_warnings": loss_order_warnings,
        "warnings": warnings,
        "errors": errors,
    }
    _PREVIEW_CACHE[preview_id] = {
        "created_at": time.time(),
        "parsed": parsed_payload,
    }

    return {
        "preview_id": preview_id,
        "filename": filename,
        "sheets_found": wb.sheetnames,
        "summary": {
            "products_total": len(parsed_products),
            "products_new": sum(1 for p in parsed_products if not p["is_existing"]),
            "products_update": sum(1 for p in parsed_products if p["is_existing"]),
            "customers_total": len(parsed_customers),
            "customers_new": sum(1 for c in parsed_customers if not c["is_existing"]),
            "customers_update": sum(1 for c in parsed_customers if c["is_existing"]),
            "orders_valid_rows": len(valid_order_rows),
            "orders_unique_codes": len({o["order_code"] for o in valid_order_rows}),
            "orders_duplicate_in_file": len(duplicate_order_rows),
            "orders_already_in_db": len(already_in_db_rows),
            "orders_loss_warnings": len(loss_order_warnings),
            "errors_count": len(errors),
            "total_valid_revenue": round(sum(o["revenue"] for o in valid_order_rows), 2),
            "total_valid_gross_profit": round(
                sum(o["gross_profit"] for o in valid_order_rows), 2
            ),
        },
        "duplicates": [
            {
                "row": d["row"],
                "first_row": d["first_row"],
                "order_code": d["order_code"],
                "sku": d["sku"],
                "revenue": d["revenue"],
                "reason": d["reason"],
            }
            for d in duplicate_order_rows
        ],
        "already_in_db": already_in_db_rows[:50],
        "loss_warnings": loss_order_warnings[:50],
        "warnings": warnings[:50],
        "errors": errors[:100],
    }


def commit_preview_import(
    db: DatabaseManager,
    preview_id: str,
    duplicate_mode: str = "skip",
) -> dict[str, Any]:
    _cleanup_cache()
    cached = _PREVIEW_CACHE.get(preview_id)
    if not cached:
        raise RepositoryError(
            "Phiên xem trước (Dry-Run Preview) đã hết hạn hoặc không tồn tại. Vui lòng tải lại file để xem trước.",
            404,
        )
    parsed = cached["parsed"]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    products_upserted = 0
    customers_upserted = 0
    campaigns_added = 0
    orders_inserted = 0
    items_inserted = 0
    duplicates_skipped = 0
    duplicates_imported = 0

    with db.transaction() as conn:
        for p in parsed["products"]:
            conn.execute(
                """
                INSERT INTO products (sku, name, category, unit, cost_price, sale_price, stock_qty, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(sku) DO UPDATE SET
                    name = excluded.name,
                    category = excluded.category,
                    unit = excluded.unit,
                    cost_price = excluded.cost_price,
                    sale_price = excluded.sale_price,
                    updated_at = excluded.updated_at
                """,
                (
                    p["sku"],
                    p["name"],
                    p["category"],
                    p["unit"],
                    p["cost_price"],
                    p["sale_price"],
                    p["stock_qty"],
                    now,
                    now,
                ),
            )
            products_upserted += 1

        for c in parsed["customers"]:
            conn.execute(
                """
                INSERT INTO customers (
                    customer_code, full_name, phone, email, gender, segment,
                    city, region, address, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(customer_code) DO UPDATE SET
                    full_name = excluded.full_name,
                    phone = COALESCE(excluded.phone, customers.phone),
                    email = COALESCE(excluded.email, customers.email),
                    gender = COALESCE(excluded.gender, customers.gender),
                    segment = excluded.segment,
                    city = COALESCE(excluded.city, customers.city),
                    region = COALESCE(excluded.region, customers.region),
                    address = COALESCE(excluded.address, customers.address),
                    updated_at = excluded.updated_at
                """,
                (
                    c["customer_code"],
                    c["full_name"],
                    c["phone"],
                    c["email"],
                    c["gender"],
                    c["segment"],
                    c["city"],
                    c["region"],
                    c["address"],
                    now,
                    now,
                ),
            )
            customers_upserted += 1

        rows_to_insert = list(parsed["valid_order_rows"])
        if duplicate_mode == "import_with_warning":
            for idx, d in enumerate(parsed["duplicate_order_rows"], start=1):
                dup_copy = dict(d)
                dup_copy["order_code"] = f"{d['order_code']}-DUP{idx}"
                dup_copy["note"] = (
                    f"Cảnh báo: dòng trùng hoàn toàn từ mã {d['order_code']} (dòng {d['row']} Excel)."
                )
                rows_to_insert.append(dup_copy)
                duplicates_imported += 1
        else:
            duplicates_skipped = len(parsed["duplicate_order_rows"])

        for row in rows_to_insert:
            cname = row["campaign_name"]
            vcode = row["voucher_code"]
            ex_c = conn.execute(
                "SELECT id FROM campaigns WHERE campaign_name = ?", (cname,)
            ).fetchone()
            if not ex_c:
                v_to_use = vcode
                if v_to_use:
                    v_col = conn.execute(
                        "SELECT id FROM campaigns WHERE voucher_code = ?", (v_to_use,)
                    ).fetchone()
                    if v_col:
                        v_to_use = None
                conn.execute(
                    """
                    INSERT OR IGNORE INTO campaigns (campaign_name, voucher_code, description, is_active, created_at, updated_at)
                    VALUES (?, ?, 'Tự động tạo khi import dữ liệu', 1, ?, ?)
                    """,
                    (cname, v_to_use, now, now),
                )
                campaigns_added += 1

        grouped: dict[str, list[dict[str, Any]]] = {}
        for row in rows_to_insert:
            grouped.setdefault(row["order_code"], []).append(row)

        for code, group_rows in grouped.items():
            head = group_rows[0]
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
                    code,
                    head["order_date"],
                    head["order_month"],
                    head["customer_code"],
                    head["customer_segment_snapshot"],
                    head["shipping_city"],
                    head["shipping_region"],
                    head["shipping_fee"],
                    head["channel"],
                    head["campaign_name"],
                    head["traffic_source"],
                    head["voucher_code"],
                    head["rating"],
                    head.get("note"),
                    now,
                ),
            )
            order_id = int(cur.lastrowid)
            orders_inserted += 1
            for it in group_rows:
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
                items_inserted += 1

    _PREVIEW_CACHE.pop(preview_id, None)

    return {
        "status": "success",
        "products_upserted": products_upserted,
        "customers_upserted": customers_upserted,
        "campaigns_added": campaigns_added,
        "orders_inserted": orders_inserted,
        "order_items_inserted": items_inserted,
        "duplicates_skipped": duplicates_skipped,
        "duplicates_imported": duplicates_imported,
        "already_in_db_skipped": len(parsed["already_in_db_rows"]),
    }


def export_excel_workbook(db: DatabaseManager) -> bytes:
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=14, bold=True, color="1E3A8A")
    bold_font = Font(name="Calibri", size=11, bold=True)

    with db.connection() as conn:
        order_rows = conn.execute(
            "SELECT * FROM v_order_flat ORDER BY order_date DESC, order_code ASC"
        ).fetchall()
        product_rows = conn.execute(
            "SELECT sku, name, category, unit, cost_price, sale_price, stock_qty FROM products ORDER BY sku ASC"
        ).fetchall()
        customer_rows = conn.execute(
            "SELECT * FROM v_customer_performance ORDER BY customer_code ASC"
        ).fetchall()
        seg_rows = conn.execute(
            """
            SELECT segment, COUNT(*) AS cnt, COALESCE(SUM(total_revenue), 0) AS rev
            FROM v_customer_performance
            GROUP BY segment
            ORDER BY CASE segment WHEN 'VIP' THEN 1 WHEN 'Quay lại' THEN 2 ELSE 3 END
            """
        ).fetchall()

    ws_o = wb.active
    ws_o.title = "Đơn hàng"
    o_headers = [
        "Mã đơn hàng", "Tháng", "Ngày đặt", "Mã khách", "Phân khúc khách",
        "Thành phố", "Khu vực", "Mã sản phẩm", "Tên sản phẩm", "Ngành hàng",
        "Số lượng", "Giá bán", "Giá vốn", "Giảm giá", "Doanh thu",
        "Lợi nhuận gộp", "Phí vận chuyển", "Kênh bán", "Chiến dịch",
        "Nguồn traffic", "Mã voucher", "Đánh giá sao", "Tên khách hàng",
    ]
    ws_o.append(o_headers)
    for c_idx in range(1, len(o_headers) + 1):
        cell = ws_o.cell(1, c_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r in order_rows:
        ws_o.append([
            r["order_code"], r["order_month"], r["order_date"], r["customer_code"],
            r["customer_segment_snapshot"], r["shipping_city"], r["shipping_region"],
            r["sku"], r["product_name_snapshot"], r["category_snapshot"],
            r["quantity"], r["unit_sale_price"], r["unit_cost_price"],
            r["discount_amount"], r["revenue"], r["gross_profit"],
            r["shipping_fee"], r["channel"], r["campaign_name"],
            r["traffic_source"], r["voucher_code"], r["rating"], r["customer_name"],
        ])
    ws_o.freeze_panes = "A2"

    ws_p = wb.create_sheet("Danh mục sản phẩm")
    p_headers = ["Mã SKU", "Tên sản phẩm", "Ngành hàng", "Đơn vị", "Giá vốn", "Giá bán", "Tồn kho"]
    ws_p.append(p_headers)
    for c_idx in range(1, len(p_headers) + 1):
        cell = ws_p.cell(1, c_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r in product_rows:
        ws_p.append([r["sku"], r["name"], r["category"], r["unit"], r["cost_price"], r["sale_price"], r["stock_qty"]])
    ws_p.freeze_panes = "A2"

    ws_c = wb.create_sheet("Khách hàng")
    ws_c.cell(2, 2, "QUẢN LÝ HỒ SƠ & HIỆU SUẤT KHÁCH HÀNG").font = title_font
    total_c = len(customer_rows)
    vip_c = sum(1 for r in customer_rows if r["segment"] == "VIP")
    ret_c = sum(1 for r in customer_rows if r["segment"] == "Quay lại")
    total_rev = sum(float(r["total_revenue"] or 0) for r in customer_rows)
    total_ord = sum(int(r["order_count"] or 0) for r in customer_rows)
    avg_rev_c = round(total_rev / total_c, 2) if total_c else 0

    for col_i, label, val in [
        (2, "TỔNG KHÁCH HÀNG", total_c),
        (4, "KHÁCH VIP", vip_c),
        (6, "KHÁCH QUAY LẠI", ret_c),
        (8, "TỔNG DOANH THU", round(total_rev, 2)),
        (9, "DOANH THU TB / KHÁCH", avg_rev_c),
    ]:
        ws_c.cell(4, col_i, label).font = bold_font
        ws_c.cell(5, col_i, val).font = bold_font
    ws_c.cell(6, 8, f"{total_ord} đơn hàng")

    c_headers = [
        "Mã khách", "Họ và tên", "Số điện thoại", "Email", "Giới tính",
        "Phân khúc", "Thành phố", "Khu vực", "Số đơn hàng", "Tổng sản phẩm",
        "Tổng doanh thu", "Tổng lợi nhuận", "Giá trị TB/Đơn", "Đơn gần nhất",
        "Đánh giá TB", "Địa chỉ",
    ]
    for offset, h in enumerate(c_headers):
        cell = ws_c.cell(8, 2 + offset, h)
        cell.fill = header_fill
        cell.font = header_font
    for idx, r in enumerate(customer_rows, start=9):
        vals = [
            r["customer_code"], r["full_name"], r["phone"], r["email"], r["gender"],
            r["segment"], r["city"], r["region"], r["order_count"], r["total_quantity"],
            round(float(r["total_revenue"] or 0), 2), round(float(r["total_gross_profit"] or 0), 2),
            round(float(r["avg_order_value"] or 0), 2), r["last_order_date"],
            round(float(r["avg_rating"]), 2) if r["avg_rating"] is not None else None, r["address"],
        ]
        for offset, val in enumerate(vals):
            ws_c.cell(idx, 2 + offset, val)

    for offset, h in enumerate(["Phân khúc", "Số khách hàng", "Tổng doanh thu"]):
        cell = ws_c.cell(8, 19 + offset, h)
        cell.fill = header_fill
        cell.font = header_font
    for idx, sr in enumerate(seg_rows, start=9):
        ws_c.cell(idx, 19, sr["segment"])
        ws_c.cell(idx, 20, sr["cnt"])
        ws_c.cell(idx, 21, round(float(sr["rev"] or 0), 2))

    for ws in (ws_o, ws_p, ws_c):
        for col in ws.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col[:100]:
                v = str(cell.value or "")
                max_len = max(max_len, len(v))
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 42)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_csv_bytes(db: DatabaseManager, entity: str = "orders") -> tuple[bytes, str]:
    output = io.StringIO()
    writer = csv.writer(output)
    with db.connection() as conn:
        if entity == "products":
            rows = conn.execute(
                "SELECT sku, name, category, unit, cost_price, sale_price, stock_qty, is_active FROM products ORDER BY sku ASC"
            ).fetchall()
            writer.writerow(["Mã SKU", "Tên sản phẩm", "Ngành hàng", "Đơn vị", "Giá vốn", "Giá bán", "Tồn kho", "Đang kinh doanh"])
            for r in rows:
                writer.writerow(list(r))
            fname = "danh_muc_san_pham.csv"
        elif entity == "customers":
            rows = conn.execute(
                """
                SELECT customer_code, full_name, phone, email, gender, segment, city, region,
                       order_count, total_quantity, total_revenue, total_gross_profit,
                       avg_order_value, last_order_date, avg_rating, address
                FROM v_customer_performance ORDER BY customer_code ASC
                """
            ).fetchall()
            writer.writerow([
                "Mã khách", "Họ và tên", "Số điện thoại", "Email", "Giới tính", "Phân khúc",
                "Thành phố", "Khu vực", "Số đơn hàng", "Tổng sản phẩm", "Tổng doanh thu",
                "Tổng lợi nhuận", "Giá trị TB/Đơn", "Đơn gần nhất", "Đánh giá TB", "Địa chỉ",
            ])
            for r in rows:
                writer.writerow(list(r))
            fname = "khach_hang.csv"
        else:
            rows = conn.execute(
                "SELECT * FROM v_order_flat ORDER BY order_date DESC, order_code ASC"
            ).fetchall()
            writer.writerow([
                "Mã đơn hàng", "Tháng", "Ngày đặt", "Mã khách", "Phân khúc khách",
                "Thành phố", "Khu vực", "Mã sản phẩm", "Tên sản phẩm", "Ngành hàng",
                "Số lượng", "Giá bán", "Giá vốn", "Giảm giá", "Doanh thu", "Lợi nhuận gộp",
                "Phí vận chuyển", "Kênh bán", "Chiến dịch", "Nguồn traffic", "Mã voucher",
                "Đánh giá sao", "Tên khách hàng",
            ])
            for r in rows:
                writer.writerow(list(r))
            fname = "don_hang.csv"
    return output.getvalue().encode("utf-8-sig"), fname
