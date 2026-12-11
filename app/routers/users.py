from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.db.database import get_db
from app.db.repositories import UserRepository
from app.schemas.models import UserCreate, UserUpdate
from app.services.auth import require_admin

router = APIRouter(
    prefix="/api/users",
    tags=["Users"],
    dependencies=[Depends(require_admin)],
)


@router.get("")
def list_users(
    search: str | None = Query(None),
    role: str | None = Query(None),
    active_only: bool | None = Query(None),
):
    repo = UserRepository(get_db())
    return repo.list_users(search=search or None, role=role or None, active_only=active_only)


@router.post("", status_code=201)
def create_user(payload: UserCreate):
    repo = UserRepository(get_db())
    return repo.create(payload.model_dump())


@router.put("/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdate,
    admin: dict = Depends(require_admin),
):
    repo = UserRepository(get_db())
    return repo.update(
        user_id,
        payload.model_dump(exclude_unset=True),
        acting_user_id=int(admin["id"]),
    )


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    admin: dict = Depends(require_admin),
):
    repo = UserRepository(get_db())
    repo.delete(user_id, acting_user_id=int(admin["id"]))
    return {"status": "deleted", "id": user_id}
