from __future__ import annotations

import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from app.config import (
    BACKUP_DIR,
    BUNDLED_DB_PATH,
    DEFAULT_CAMPAIGNS,
    DEFAULT_GSHEET_URL,
    IS_VERCEL,
    SCHEMA_PATH,
    get_db_path,
)


class DatabaseManager:
    """Thin SQLite3 persistence layer isolated for future MySQL migration."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else get_db_path()

    def ensure_dirs(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        if IS_VERCEL and not self.db_path.exists() and BUNDLED_DB_PATH.exists():
            shutil.copy2(BUNDLED_DB_PATH, self.db_path)

    def connect(self) -> sqlite3.Connection:
        self.ensure_dirs()
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 10000;")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            conn.execute("BEGIN")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        self.ensure_dirs()
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        with self.connection() as conn:
            conn.executescript(schema_sql)
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            for name, voucher, desc in DEFAULT_CAMPAIGNS:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO campaigns (campaign_name, voucher_code, description, is_active)
                    VALUES (?, ?, ?, 1)
                    """,
                    (name, voucher, desc),
                )
            default_settings = [
                ("auto_deduct_stock", "0"),
                ("low_stock_threshold", "10"),
                ("default_gsheet_url", DEFAULT_GSHEET_URL),
            ]
            for key, val in default_settings:
                conn.execute(
                    "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
                    (key, val),
                )
            # Seed default auth secret & admin/staff accounts if users table is empty
            import secrets as _secrets
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('auth_secret_key', ?)",
                (_secrets.token_hex(32),),
            )
            user_cnt = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if user_cnt == 0:
                from app.services.auth import hash_password

                conn.execute(
                    """
                    INSERT OR IGNORE INTO users (username, full_name, email, phone, role, password_hash, is_active)
                    VALUES (?, ?, ?, ?, 'admin', ?, 1)
                    """,
                    ("admin", "Quản trị viên", "admin@salesapp.local", None, hash_password("admin123")),
                )
                conn.execute(
                    """
                    INSERT OR IGNORE INTO users (username, full_name, email, phone, role, password_hash, is_active)
                    VALUES (?, ?, ?, ?, 'staff', ?, 1)
                    """,
                    ("nhanvien", "Nhân viên bán hàng", "nhanvien@salesapp.local", None, hash_password("123456")),
                )
            conn.commit()

    def create_backup(self, target_dir: Path | None = None, prefix: str = "sales_app") -> Path:
        self.ensure_dirs()
        out_dir = target_dir or BACKUP_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = out_dir / f"{prefix}_{ts}.db"
        with self.connection() as src:
            dst = sqlite3.connect(str(backup_file))
            try:
                src.backup(dst)
            finally:
                dst.close()
        return backup_file

    def restore_from_file(self, source_db_path: Path) -> Path:
        """Validate uploaded SQLite file, create safety backup first, then replace active DB."""
        if not source_db_path.exists():
            raise ValueError("File backup không tồn tại.")

        test_conn = sqlite3.connect(str(source_db_path))
        try:
            integrity = test_conn.execute("PRAGMA integrity_check;").fetchone()
            if not integrity or integrity[0].lower() != "ok":
                raise ValueError("File SQLite bị lỗi cấu trúc (integrity_check failed).")
            tables = {
                row[0]
                for row in test_conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            required = {"products", "customers", "campaigns", "orders", "order_items"}
            missing = required - tables
            if missing:
                raise ValueError(
                    f"File backup thiếu các bảng bắt buộc: {', '.join(sorted(missing))}"
                )
        finally:
            test_conn.close()

        safety_backup = self.create_backup(prefix="pre_restore_backup")

        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(self.db_path) + suffix)
            if sidecar.exists():
                sidecar.unlink()

        shutil.copy2(source_db_path, self.db_path)
        self.init_db()
        return safety_backup


_db_manager: DatabaseManager | None = None


def get_db() -> DatabaseManager:
    global _db_manager
    target = get_db_path()
    if _db_manager is None or _db_manager.db_path != target:
        _db_manager = DatabaseManager(target)
    return _db_manager
