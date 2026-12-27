
from app.db.database import SessionLocal
from app.models import User

db = SessionLocal()

try:
    email = "twiggy-test@example.com"

    user = db.query(User).filter(User.email == email).first()

    if not user:
        user = User(
            email=email,
            name="Twiggy Test User",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    print("Test user ready!")
    print("User ID:", user.id)
    print("Email:", user.email)

except Exception:
    db.rollback()
    raise

finally:
    db.close()
