from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.db.database import get_db
from app.db.repositories import CampaignRepository
from app.schemas.models import CampaignCreate, CampaignUpdate
from app.services.auth import require_user

router = APIRouter(
    prefix="/api/campaigns",
    tags=["Campaigns"],
    dependencies=[Depends(require_user)],
)


@router.get("")
def list_campaigns(include_inactive: bool = Query(True)):
    repo = CampaignRepository(get_db())
    return {"items": repo.list_campaigns(include_inactive=include_inactive)}


@router.get("/analytics")
def get_marketing_analytics(
    month: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    channel: str | None = Query(None),
):
    repo = CampaignRepository(get_db())
    return repo.get_analytics(
        month=month or None,
        date_from=date_from or None,
        date_to=date_to or None,
        channel=channel or None,
    )


@router.post("", status_code=201)
def create_campaign(payload: CampaignCreate):
    repo = CampaignRepository(get_db())
    return repo.create(payload.model_dump())


@router.put("/{campaign_id}")
def update_campaign(campaign_id: int, payload: CampaignUpdate):
    repo = CampaignRepository(get_db())
    return repo.update(campaign_id, payload.model_dump(exclude_unset=True))


@router.delete("/{campaign_id}")
def delete_campaign(campaign_id: int):
    repo = CampaignRepository(get_db())
    repo.delete(campaign_id)
    return {"status": "deleted", "id": campaign_id}
