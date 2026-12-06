"""
Authentication & Multi-User Profile Routes for CSE-AI-04 2-Wheeler Platform.
Supports registration, sign-in, sign-out, token verification, demo user seeding,
and theme/vehicle preference persistence.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import AsyncSessionLocal, get_db
from src.db.models import NotificationModel, TripModel, UserModel

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication & Users"])

_TOKEN_SECRET = os.environ.get("AI04_AUTH_SECRET", "elespa-2w-rider-secret-2026").encode("utf-8")
VALID_THEMES = {"cyber", "sunset", "emerald", "daylight"}


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, digest_hex = stored_hash.split("$", 1)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return hmac.compare_digest(dk.hex(), digest_hex)
    except Exception:
        return False


def create_access_token(user_id: str, email: str, ttl_seconds: int = 86400 * 7) -> str:
    payload = {
        "uid": user_id,
        "email": email,
        "exp": int(time.time()) + ttl_seconds,
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
    sig = hmac.new(_TOKEN_SECRET, raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        raw, sig = token.split(".", 1)
        expected = hmac.new(_TOKEN_SECRET, raw.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


async def get_optional_user(
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> Optional[UserModel]:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload or "uid" not in payload:
        return None
    res = await db.execute(select(UserModel).where(UserModel.user_id == payload["uid"]))
    return res.scalar_one_or_none()


async def get_current_user(
    user: Optional[UserModel] = Depends(get_optional_user),
) -> UserModel:
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    vehicle_id: str = Field(default="HEV-ACTIVA-0401", min_length=3, max_length=64)
    scooter_model: str = Field(default="Honda Activa 6G Hybrid EV", max_length=80)
    preferred_theme: str = Field(default="cyber")


class LoginRequest(BaseModel):
    email: str
    password: str


class PreferencesRequest(BaseModel):
    preferred_theme: Optional[str] = None
    vehicle_id: Optional[str] = None
    scooter_model: Optional[str] = None


def _serialize_user(user: UserModel) -> Dict[str, Any]:
    return {
        "user_id": user.user_id,
        "name": user.name,
        "email": user.email,
        "vehicle_id": user.vehicle_id,
        "scooter_model": user.scooter_model,
        "preferred_theme": user.preferred_theme,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


DEMO_ACCOUNTS = [
    {
        "name": "Neeraj Shetye",
        "email": "neeraj@elespa.ai",
        "password": "RiderDemo123",
        "vehicle_id": "HEV-MH12-ACTIVA01",
        "scooter_model": "Honda Activa 6G + Votol EM-30S",
        "preferred_theme": "cyber",
    },
    {
        "name": "Vignesh Shetty",
        "email": "vignesh@elespa.ai",
        "password": "RiderDemo123",
        "vehicle_id": "HEV-MH12-SCOOT02",
        "scooter_model": "Elespa 2W Prototype (16S LiFePO4)",
        "preferred_theme": "sunset",
    },
]


async def seed_demo_users() -> None:
    """Ensure demo rider accounts exist for instant evaluation."""
    async with AsyncSessionLocal() as db:
        for acc in DEMO_ACCOUNTS:
            res = await db.execute(select(UserModel).where(UserModel.email == acc["email"]))
            if res.scalar_one_or_none() is None:
                db.add(
                    UserModel(
                        name=acc["name"],
                        email=acc["email"],
                        password_hash=hash_password(acc["password"]),
                        vehicle_id=acc["vehicle_id"],
                        scooter_model=acc["scooter_model"],
                        preferred_theme=acc["preferred_theme"],
                    )
                )
        await db.commit()


@router.get("/demo-users", response_model=List[Dict[str, str]])
async def list_demo_users():
    """Return available demo accounts (for quick evaluator sign-in)."""
    return [
        {
            "name": d["name"],
            "email": d["email"],
            "password": d["password"],
            "vehicle_id": d["vehicle_id"],
            "scooter_model": d["scooter_model"],
            "preferred_theme": d["preferred_theme"],
        }
        for d in DEMO_ACCOUNTS
    ]


@router.post("/register", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
async def register_user(req: RegisterRequest, db: AsyncSession = Depends(get_db)):
    email_norm = req.email.strip().lower()
    existing = await db.execute(select(UserModel).where(UserModel.email == email_norm))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    theme = req.preferred_theme if req.preferred_theme in VALID_THEMES else "cyber"
    user = UserModel(
        name=req.name.strip(),
        email=email_norm,
        password_hash=hash_password(req.password),
        vehicle_id=req.vehicle_id.strip(),
        scooter_model=req.scooter_model.strip(),
        preferred_theme=theme,
    )
    db.add(user)
    await db.flush()

    db.add(
        NotificationModel(
            user_id=user.user_id,
            severity="SUCCESS",
            category="ACCOUNT",
            title="Welcome to Elespa 2W Rider Intelligence",
            message=f"Account ready for {user.scooter_model} ({user.vehicle_id}). Use W/A/S/D/P in Ride Studio to start riding!",
        )
    )
    await db.commit()
    await db.refresh(user)

    token = create_access_token(user.user_id, user.email)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/login", response_model=Dict[str, Any])
async def login_user(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    email_norm = req.email.strip().lower()
    res = await db.execute(select(UserModel).where(UserModel.email == email_norm))
    user = res.scalar_one_or_none()
    if user is None or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    token = create_access_token(user.user_id, user.email)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/logout", response_model=Dict[str, str])
async def logout_user():
    return {"status": "SIGNED_OUT"}


@router.get("/me", response_model=Dict[str, Any])
async def get_me(user: UserModel = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    trip_stats = await db.execute(
        select(
            func.count(TripModel.trip_id),
            func.coalesce(func.avg(TripModel.final_score), 100.0),
            func.coalesce(func.sum(TripModel.total_distance_km), 0.0),
            func.coalesce(func.max(TripModel.max_lean_angle_deg), 0.0),
        ).where(TripModel.user_id == user.user_id)
    )
    cnt, avg_score, total_dist, max_lean = trip_stats.one()

    unread_res = await db.execute(
        select(func.count(NotificationModel.notification_id)).where(
            NotificationModel.user_id == user.user_id,
            NotificationModel.is_read == False,  # noqa: E712
        )
    )
    unread_cnt = unread_res.scalar_one()

    return {
        "user": _serialize_user(user),
        "career_stats": {
            "total_trips": int(cnt or 0),
            "avg_safety_score": round(float(avg_score or 100.0), 1),
            "total_distance_km": round(float(total_dist or 0.0), 2),
            "max_lean_deg": round(float(max_lean or 0.0), 1),
            "unread_notifications": int(unread_cnt or 0),
        },
    }


@router.patch("/preferences", response_model=Dict[str, Any])
async def update_preferences(
    req: PreferencesRequest,
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if req.preferred_theme and req.preferred_theme in VALID_THEMES:
        user.preferred_theme = req.preferred_theme
    if req.vehicle_id and req.vehicle_id.strip():
        user.vehicle_id = req.vehicle_id.strip()
    if req.scooter_model and req.scooter_model.strip():
        user.scooter_model = req.scooter_model.strip()
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return {"user": _serialize_user(user)}
