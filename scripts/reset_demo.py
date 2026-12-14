from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "server"
sys.path.insert(0, str(SERVER))
sys.path.insert(0, str(ROOT))

from app.database.session import SessionLocal  # noqa: E402
import app.models  # noqa: F401, E402
from app.models.user import User  # noqa: E402
from app.services.demo_service import load_demo_incident_for_user  # noqa: E402


def main():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "demo.user@echo.local").first()
        if not user:
            print("Demo user does not exist yet. Run scripts/seed_demo.py first.")
            return
        inc = load_demo_incident_for_user(db, user, reset_existing=True)
        print(f"Reset demo incident '{inc.title}' ({inc.id}) with 6 fresh synthetic files.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
