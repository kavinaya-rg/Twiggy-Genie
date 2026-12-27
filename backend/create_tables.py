from app.db.database import engine
from app.db.base import Base
import app.models


def create_tables():
    print("Creating database tables...")

    Base.metadata.create_all(bind=engine)

    print("All database tables created successfully!")


if __name__ == "__main__":
    create_tables()