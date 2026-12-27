from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.guardrails import allergen_set
from app.db.database import get_db
from app.models import User
from app.schemas.profile import Profile

router = APIRouter(prefix="/profile", tags=["Profile"])


@router.get("", response_model=Profile)
def get_profile(current_user: User = Depends(get_current_user)):
    return current_user.profile or {}


@router.put("", response_model=Profile)
def update_profile(
    profile: Profile,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = profile.model_dump()
    data["allergens"] = sorted(allergen_set(profile.allergens))
    current_user.profile = data
    db.commit()
    return data
