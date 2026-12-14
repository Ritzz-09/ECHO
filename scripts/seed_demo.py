from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "server"
sys.path.insert(0, str(SERVER))
sys.path.insert(0, str(ROOT))

from app.core.security import hash_password  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
import app.models  # noqa: F401, E402
from app.models.user import User  # noqa: E402
from app.services.demo_service import load_demo_incident_for_user  # noqa: E402


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        demo_email = "demo.user@echo.local"
        user = db.query(User).filter(User.email == demo_email).first()
        if not user:
            user = User(
                email=demo_email,
                full_name="DEMO Victim User",
                password_hash=hash_password("DemoEcho2026!"),
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        inc = load_demo_incident_for_user(db, user, reset_existing=False)
        print(f"Seeded demo user '{demo_email}' (password: DemoEcho2026!) and incident '{inc.title}' ({inc.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
