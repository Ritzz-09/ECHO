from __future__ import annotations

import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import (
    create_access_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.database.session import get_db
from app.models.user import User
from app.schemas import (
    AuthTokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    err = validate_password_strength(payload.password)
    if err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=err)

    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        full_name=payload.full_name.strip() or email.split("@")[0],
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        user_id=user.id,
        action="USER_REGISTERED",
        resource_type="USER",
        resource_id=user.id,
        details={"email": user.email},
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, {"email": user.email})
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login_user(payload: UserLoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    record_audit_event(
        db,
        user_id=user.id,
        action="USER_LOGGED_IN",
        resource_type="USER",
        resource_id=user.id,
    )
    db.commit()

    token = create_access_token(user.id, {"email": user.email})
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.post("/demo-session", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def create_demo_session(db: Session = Depends(get_db)):
    """Create an isolated ephemeral sandbox account for hackathon/jury evaluation."""
    sandbox_id = uuid.uuid4().hex[:10]
    email = f"jury-{sandbox_id}@demo.echo.local"
    user = User(
        email=email,
        full_name=f"Jury Reviewer ({sandbox_id[:6]})",
        password_hash=hash_password(secrets.token_urlsafe(32)),
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        user_id=user.id,
        action="JURY_DEMO_SESSION_CREATED",
        resource_type="USER",
        resource_id=user.id,
        details={"email": user.email, "sandbox": True},
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, {"email": user.email})
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))
