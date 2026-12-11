from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends, Query

from app.db.database import get_db
from app.db.repositories import OrderRepository, RepositoryError
from app.schemas.models import OrderCreate, OrderUpdate
from app.services.auth import require_user

router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"],
    dependencies=[Depends(require_user)],
)


@router.get("")
def list_orders(
    search: str | None = Query(None),
    month: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    channel: str | None = Query(None),
    campaign_name: str | None = Query(None),
    traffic_source: str | None = Query(None),
    region: str | None = Query(None),
    city: str | None = Query(None),
    rating: str | None = Query(None),
    loss_only: bool = Query(False),
    segment: str | None = Query(None),
    category: str | None = Query(None),
    sort_by: str = Query("order_date"),
    sort_dir: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=500),
):
    repo = OrderRepository(get_db())
    return repo.list_orders(
        search=search or None,
        month=month or None,
        date_from=date_from or None,
        date_to=date_to or None,
        channel=channel or None,
        campaign_name=campaign_name or None,
        traffic_source=traffic_source or None,
        region=region or None,
        city=city or None,
        rating=rating or None,
        loss_only=loss_only,
        segment=segment or None,
        category=category or None,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/next-code")
def get_next_order_code(order_date: str | None = Query(None)):
    d = order_date or date.today().strftime("%Y-%m-%d")
    repo = OrderRepository(get_db())
    return {"order_code": repo.generate_next_code(d)}


@router.get("/{order_id}")
def get_order(order_id: int):
    repo = OrderRepository(get_db())
    order = repo.get_by_id(order_id)
    if not order:
        raise RepositoryError("Không tìm thấy đơn hàng.", 404)
    return order


@router.post("", status_code=201)
def create_order(payload: OrderCreate):
    repo = OrderRepository(get_db())
    return repo.create(payload.model_dump())


@router.put("/{order_id}")
def update_order(order_id: int, payload: OrderUpdate):
    repo = OrderRepository(get_db())
    return repo.update(order_id, payload.model_dump())


@router.delete("/{order_id}")
def delete_order(order_id: int):
    repo = OrderRepository(get_db())
    repo.delete(order_id)
    return {"status": "deleted", "id": order_id}
