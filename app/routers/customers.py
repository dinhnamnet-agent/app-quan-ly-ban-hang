from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.db.database import get_db
from app.db.repositories import CustomerRepository, RepositoryError
from app.schemas.models import CustomerCreate, CustomerUpdate
from app.services.auth import require_user

router = APIRouter(
    prefix="/api/customers",
    tags=["Customers"],
    dependencies=[Depends(require_user)],
)


@router.get("")
def list_customers(
    search: str | None = Query(None),
    segment: str | None = Query(None),
    region: str | None = Query(None),
    city: str | None = Query(None),
    sort_by: str = Query("customer_code"),
    sort_dir: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=500),
):
    repo = CustomerRepository(get_db())
    return repo.list_customers(
        search=search or None,
        segment=segment or None,
        region=region or None,
        city=city or None,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/next-code")
def get_next_customer_code():
    repo = CustomerRepository(get_db())
    return {"customer_code": repo.generate_next_code()}


@router.get("/{customer_code}/profile360")
def get_customer_360(customer_code: str):
    repo = CustomerRepository(get_db())
    return repo.get_profile_360(customer_code)


@router.get("/{customer_code}")
def get_customer(customer_code: str):
    repo = CustomerRepository(get_db())
    cust = repo.get_by_code(customer_code)
    if not cust:
        raise RepositoryError(f"Không tìm thấy khách hàng '{customer_code}'.", 404)
    return cust


@router.post("", status_code=201)
def create_customer(payload: CustomerCreate):
    repo = CustomerRepository(get_db())
    return repo.create(payload.model_dump())


@router.put("/{customer_code}")
def update_customer(customer_code: str, payload: CustomerUpdate):
    repo = CustomerRepository(get_db())
    return repo.update(customer_code, payload.model_dump(exclude_unset=True))


@router.delete("/{customer_code}")
def delete_customer(customer_code: str):
    repo = CustomerRepository(get_db())
    repo.delete(customer_code)
    return {"status": "deleted", "customer_code": customer_code}
