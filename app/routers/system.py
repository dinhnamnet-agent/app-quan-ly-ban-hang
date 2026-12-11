from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse, Response

from app.config import (
    ALLOWED_CATEGORIES,
    ALLOWED_CHANNELS,
    ALLOWED_GENDERS,
    ALLOWED_REGIONS,
    ALLOWED_SEGMENTS,
    ALLOWED_TRAFFIC_SOURCES,
    ALLOWED_UNITS,
    BACKUP_DIR,
    CITY_REGION_MAP,
    DEFAULT_GSHEET_URL,
)
from app.db.database import get_db
from app.db.repositories import RepositoryError, SettingsRepository
from app.schemas.models import (
    CommitImportRequest,
    GoogleSheetImportRequest,
    SettingsUpdate,
)
from app.services.auth import require_admin, require_user
from app.services.import_export import (
    commit_preview_import,
    export_csv_bytes,
    export_excel_workbook,
    fetch_xlsx_from_url,
    parse_xlsx_for_preview,
)

router = APIRouter(prefix="/api/system", tags=["System"])


@router.get("/health")
def health_check():
    db = get_db()
    with db.connection() as conn:
        fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        jm = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        counts = {
            "products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            "customers": conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
            "campaigns": conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0],
            "orders": conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "order_items": conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0],
            "inventory_logs": conn.execute("SELECT COUNT(*) FROM inventory_logs").fetchone()[0],
        }
    db_size = db.db_path.stat().st_size if db.db_path.exists() else 0
    return {
        "status": "ok",
        "db_path": str(db.db_path),
        "db_size_bytes": db_size,
        "foreign_keys": int(fk),
        "journal_mode": str(jm),
        "counts": counts,
    }


@router.get("/meta", dependencies=[Depends(require_user)])
def get_system_meta():
    db = get_db()
    settings = SettingsRepository(db).get_all()
    backups = []
    if BACKUP_DIR.exists():
        for f in sorted(BACKUP_DIR.glob("*.db"), reverse=True)[:20]:
            st = f.stat()
            backups.append(
                {
                    "filename": f.name,
                    "size_bytes": st.st_size,
                    "modified_at": datetime.fromtimestamp(st.st_mtime).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                }
            )
    return {
        "categories": ALLOWED_CATEGORIES,
        "units": ALLOWED_UNITS,
        "genders": ALLOWED_GENDERS,
        "segments": ALLOWED_SEGMENTS,
        "regions": ALLOWED_REGIONS,
        "channels": ALLOWED_CHANNELS,
        "traffic_sources": ALLOWED_TRAFFIC_SOURCES,
        "city_region_map": CITY_REGION_MAP,
        "default_gsheet_url": settings.get("default_gsheet_url", DEFAULT_GSHEET_URL),
        "auto_deduct_stock": settings.get("auto_deduct_stock", "0") == "1",
        "low_stock_threshold": int(settings.get("low_stock_threshold", "10") or "10"),
        "backups": backups,
    }


@router.put("/settings", dependencies=[Depends(require_user)])
def update_settings(payload: SettingsUpdate):
    repo = SettingsRepository(get_db())
    if payload.auto_deduct_stock is not None:
        repo.set("auto_deduct_stock", "1" if payload.auto_deduct_stock else "0")
    if payload.low_stock_threshold is not None:
        repo.set("low_stock_threshold", str(payload.low_stock_threshold))
    if payload.default_gsheet_url is not None and payload.default_gsheet_url.strip():
        repo.set("default_gsheet_url", payload.default_gsheet_url.strip())
    return get_system_meta()


@router.post("/import/preview-gsheet", dependencies=[Depends(require_admin)])
def preview_google_sheet(payload: GoogleSheetImportRequest):
    file_bytes = fetch_xlsx_from_url(payload.url)
    return parse_xlsx_for_preview(get_db(), file_bytes, filename="google_sheet.xlsx")


@router.post("/import/preview-xlsx", dependencies=[Depends(require_admin)])
async def preview_xlsx_upload(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise RepositoryError("Vui lòng chọn file định dạng Excel (.xlsx).", 400)
    content = await file.read()
    if not content:
        raise RepositoryError("File tải lên bị rỗng.", 400)
    return parse_xlsx_for_preview(get_db(), content, filename=file.filename)


@router.post("/import/commit", dependencies=[Depends(require_admin)])
def commit_import(payload: CommitImportRequest):
    return commit_preview_import(
        get_db(),
        preview_id=payload.preview_id,
        duplicate_mode=payload.duplicate_mode,
    )


@router.get("/export/xlsx", dependencies=[Depends(require_admin)])
def export_xlsx():
    content = export_excel_workbook(get_db())
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"sales_app_export_{ts}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/csv", dependencies=[Depends(require_admin)])
def export_csv(entity: str = Query("orders", pattern="^(orders|products|customers)$")):
    content, fname = export_csv_bytes(get_db(), entity=entity)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/backup", dependencies=[Depends(require_admin)])
def download_backup():
    db = get_db()
    backup_file = db.create_backup()
    return FileResponse(
        path=str(backup_file),
        media_type="application/octet-stream",
        filename=backup_file.name,
    )


@router.post("/restore", dependencies=[Depends(require_admin)])
async def restore_backup(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".db"):
        raise RepositoryError("Vui lòng chọn file sao lưu SQLite (.db).", 400)
    content = await file.read()
    if not content or not content.startswith(b"SQLite format 3\x00"):
        raise RepositoryError("File không đúng định dạng SQLite 3 hợp lệ.", 400)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        safety_backup = get_db().restore_from_file(tmp_path)
    except ValueError as exc:
        raise RepositoryError(str(exc), 400) from exc
    finally:
        if tmp_path.exists():
            tmp_path.unlink()
    return {
        "status": "restored",
        "safety_backup": safety_backup.name,
        "health": health_check(),
    }
