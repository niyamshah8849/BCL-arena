"""Create the initial owner admin account.

Usage:
    cd backend
    python -m app.seed_admin
"""
from .database import SessionLocal, engine, Base
from .models import Admin
from .auth import hash_password
from .config import settings


def main():
    if not settings.admin_password:
        raise ValueError("Set ADMIN_PASSWORD in your .env before creating an admin account.")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        email = settings.admin_email.lower().strip()
        existing = db.query(Admin).filter(Admin.email == email).first()
        if existing:
            print(f"Admin already exists: {email}")
            return
        admin = Admin(
            name=settings.admin_name,
            email=email,
            password_hash=hash_password(settings.admin_password),
            is_owner=True,
        )
        db.add(admin)
        db.commit()
        print(f"Admin created: {email}")
        print("Use the password configured with ADMIN_PASSWORD.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
