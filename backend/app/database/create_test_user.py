
from sqlalchemy import select

from app.database.connection import SessionLocal
from app.models import User


def create_test_user():
    db = SessionLocal()

    try:
        user = db.scalar(
            select(User).where(
                User.email == "admin@udip.local"
            )
        )

        if user:
            print("Test user already exists.")
            print("User ID:", user.id)
            return

        user = User(
            username="udip_admin",
            email="admin@udip.local"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        print("TEST USER CREATED SUCCESSFULLY")
        print("User ID:", user.id)
        print("Email:", user.email)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_test_user()
