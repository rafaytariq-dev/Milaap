"""``GET /camps``: every relief camp, for any signed-in user. Changes live in ``camps_admin``."""

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUserDep, SessionDep
from app.models.camp import Camp
from app.schemas.camps import CampOut
from app.schemas.common import Envelope

router = APIRouter(prefix="/camps", tags=["camps"])


@router.get("", response_model=Envelope[list[CampOut]])
async def list_camps(_user: CurrentUserDep, session: SessionDep) -> Envelope[list[CampOut]]:
    camps = (await session.scalars(select(Camp).order_by(Camp.name))).all()
    return Envelope(data=[CampOut.model_validate(camp) for camp in camps])
