from __future__ import annotations

import argparse
import threading
import time
import webbrowser

import uvicorn

from app.config import DEFAULT_GSHEET_URL
from app.db.database import get_db
from app.services.import_export import (
    commit_preview_import,
    fetch_xlsx_from_url,
    parse_xlsx_for_preview,
)


def _open_browser_later(url: str, delay: float = 1.4) -> None:
    def _worker() -> None:
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Khởi chạy Ứng dụng Quản lý Bán hàng, CRM & Marketing Local (SQLite)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host lắng nghe (mặc định: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Cổng chạy web (mặc định: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Không tự mở trình duyệt")
    parser.add_argument(
        "--import-gsheet",
        action="store_true",
        help="Tự động tải và import dữ liệu từ Google Sheets nguồn nếu CSDL đang trống",
    )
    args = parser.parse_args()

    db = get_db()
    db.init_db()
    print(f"[SalesCore Local] CSDL SQLite sẵn sàng tại: {db.db_path}")

    if args.import_gsheet:
        with db.connection() as conn:
            order_cnt = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if order_cnt == 0:
            print("[SalesCore Local] Đang tải dữ liệu từ Google Sheets nguồn...")
            raw = fetch_xlsx_from_url(DEFAULT_GSHEET_URL)
            preview = parse_xlsx_for_preview(db, raw, filename="google_sheet.xlsx")
            res = commit_preview_import(db, preview["preview_id"], duplicate_mode="skip")
            print(
                f"[SalesCore Local] Đã nạp: {res['products_upserted']} SKU, "
                f"{res['customers_upserted']} KH, {res['orders_inserted']} đơn "
                f"(bỏ qua {res['duplicates_skipped']} dòng trùng)."
            )

    url = f"http://{args.host}:{args.port}"
    print(f"[SalesCore Local] Đang khởi động tại {url} (Nhấn Ctrl+C để dừng)")
    if not args.no_browser:
        _open_browser_later(url)

    uvicorn.run("app.main:app", host=args.host, port=args.port, reload=False, log_level="info")


if __name__ == "__main__":
    main()
