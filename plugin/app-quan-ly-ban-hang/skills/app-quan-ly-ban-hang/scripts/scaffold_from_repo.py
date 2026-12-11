"""Scaffold a new Sales & CRM Local+Vercel project from the local Golden Repo."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

GOLDEN_REPO = Path(r"d:\.LAB A.I\App - quản lý bán hàng")
EXCLUDE_NAMES = {".git", "__pycache__", ".pytest_cache", ".vercel", "backups", "skill"}


def _ignore(_src: str, names: list[str]) -> set[str]:
    return {n for n in names if n in EXCLUDE_NAMES or n.endswith((".db-wal", ".db-shm", ".pyc"))}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Khởi tạo nhanh dự án App - quản lý bán hàng từ Local Golden Repo."
    )
    parser.add_argument("--target", required=True, help="Thư mục đích cho dự án mới")
    parser.add_argument("--brand", default="App bán hàng - Gemini", help="Tên hiển thị của ứng dụng")
    parser.add_argument("--fresh-db", action="store_true", help="Tạo CSDL trống thay vì copy dữ liệu mẫu")
    args = parser.parse_args()

    if not GOLDEN_REPO.exists():
        raise SystemExit(f"[LỖI] Không tìm thấy Golden Repo tại: {GOLDEN_REPO}")

    target = Path(args.target).resolve()
    if target.exists() and any(target.iterdir()):
        raise SystemExit(f"[LỖI] Thư mục đích đã tồn tại và không rỗng: {target}")

    shutil.copytree(GOLDEN_REPO, target, ignore=_ignore)
    (target / "data" / "backups").mkdir(parents=True, exist_ok=True)

    if args.fresh_db:
        db_file = target / "data" / "sales_app.db"
        if db_file.exists():
            db_file.unlink()

    if args.brand and args.brand != "App bán hàng - Gemini":
        for rel in ("app/templates/index.html", "app/main.py"):
            p = target / rel
            if p.exists():
                text = p.read_text(encoding="utf-8")
                p.write_text(text.replace("App bán hàng - Gemini", args.brand), encoding="utf-8")

    print(f"[OK] Đã khởi tạo dự án '{args.brand}' tại: {target}")
    print("     Chạy ngay: cd \"" + str(target) + "\" && python run.py")


if __name__ == "__main__":
    main()
