from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.db.database import get_db
from app.db.repositories import DashboardRepository
from app.services.auth import require_user

router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"],
    dependencies=[Depends(require_user)],
)


@router.get("")
def get_dashboard(
    month: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    channel: str | None = Query(None),
    region: str | None = Query(None),
    category: str | None = Query(None),
    segment: str | None = Query(None),
):
    repo = DashboardRepository(get_db())
    return repo.get_overview(
        month=month or None,
        date_from=date_from or None,
        date_to=date_to or None,
        channel=channel or None,
        region=region or None,
        category=category or None,
        segment=segment or None,
    )
