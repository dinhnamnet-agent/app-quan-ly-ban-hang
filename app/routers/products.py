from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.db.database import get_db
from app.db.repositories import ProductRepository, RepositoryError, SettingsRepository
from app.schemas.models import InventoryAdjustRequest, ProductCreate, ProductUpdate
from app.services.auth import require_user

router = APIRouter(
    prefix="/api/products",
    tags=["Products"],
    dependencies=[Depends(require_user)],
)


@router.get("")
def list_products(
    search: str | None = Query(None),
    category: str | None = Query(None),
    active_only: bool | None = Query(None),
    low_stock_only: bool = Query(False),
    sort_by: str = Query("sku"),
    sort_dir: str = Query("asc"),
):
    db = get_db()
    settings = SettingsRepository(db)
    threshold = int(settings.get("low_stock_threshold", "10") or "10")
    repo = ProductRepository(db)
    items = repo.list_products(
        search=search or None,
        category=category or None,
        active_only=active_only,
        low_stock_threshold=threshold,
        low_stock_only=low_stock_only,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return {
        "items": items,
        "total": len(items),
        "auto_deduct_stock": settings.get("auto_deduct_stock", "0") == "1",
        "low_stock_threshold": threshold,
    }


@router.get("/inventory/logs")
def list_inventory_logs(
    sku: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
):
    repo = ProductRepository(get_db())
    return {"items": repo.list_inventory_logs(sku=sku or None, limit=limit)}


@router.get("/{sku}")
def get_product(sku: str):
    repo = ProductRepository(get_db())
    prod = repo.get_by_sku(sku)
    if not prod:
        raise RepositoryError(f"Không tìm thấy sản phẩm '{sku}'.", 404)
    return prod


@router.post("", status_code=201)
def create_product(payload: ProductCreate):
    repo = ProductRepository(get_db())
    return repo.create(payload.model_dump())


@router.put("/{sku}")
def update_product(sku: str, payload: ProductUpdate):
    repo = ProductRepository(get_db())
    return repo.update(sku, payload.model_dump(exclude_unset=True))


@router.post("/{sku}/adjust-stock")
def adjust_product_stock(sku: str, payload: InventoryAdjustRequest):
    repo = ProductRepository(get_db())
    return repo.adjust_stock(
        sku=sku,
        change_type=payload.change_type,
        qty_change=payload.qty_change,
        note=payload.note,
        ref_order_code=payload.ref_order_code,
    )


@router.delete("/{sku}")
def delete_product(sku: str):
    repo = ProductRepository(get_db())
    repo.delete(sku)
    return {"status": "deleted", "sku": sku}
