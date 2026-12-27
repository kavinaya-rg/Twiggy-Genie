
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import User
from app.schemas.eval import EvalProfile
from app.core.security import hash_password, create_access_token


router = APIRouter(
    prefix="/api/eval",
    tags=["Competition Evaluation"],
)


@router.post("/token")
def create_evaluation_token(
    profile: EvalProfile,
    db: Session = Depends(get_db),
):
    # Generate a unique evaluation-only user.
    unique_id = uuid.uuid4().hex

    user = User(
        name=f"Evaluation User {unique_id[:8]}",
        email=f"eval-{unique_id}@twiggy.com",
        password_hash=hash_password(secrets.token_urlsafe(32)),
        is_active=True,
        profile={
            **profile.model_dump(),
            "address": f"Test address, {profile.city}",
        },
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        raise

    token = create_access_token(user.id, minutes=24 * 60)

    return {
        "token": token
    }
