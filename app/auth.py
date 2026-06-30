"""Auth, activity, and admin routes."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import get_db

router = APIRouter()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Auth ──────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: str
    password: str


class LogoutRequest(BaseModel):
    email: str
    sessionId: str | None = None


@router.post("/auth/login")
def login(req: LoginRequest):
    db = get_db()
    user = db.users.find_one({"email": req.email}, {"_id": 0})
    if not user:
        # Auto-create user on first login (no separate registration flow)
        user = {
            "email": req.email,
            "name": req.email.split("@")[0],
            "role": "user",
            "createdAt": _now(),
            "lastLogin": _now(),
        }
        db.users.insert_one({**user, "password": req.password})
    else:
        stored_pw = db.users.find_one({"email": req.email}, {"password": 1}).get("password", "")
        if stored_pw and stored_pw != req.password:
            raise HTTPException(401, "Invalid credentials")
        db.users.update_one({"email": req.email}, {"$set": {"lastLogin": _now()}})
        user.pop("password", None)

    session_id = uuid.uuid4().hex
    db.sessions.insert_one({
        "sessionId": session_id,
        "email": req.email,
        "createdAt": _now(),
        "active": True,
    })

    return {"data": {"sessionId": session_id, "user": user}}


@router.post("/auth/logout")
def logout(req: LogoutRequest):
    db = get_db()
    if req.sessionId:
        db.sessions.update_one({"sessionId": req.sessionId}, {"$set": {"active": False, "endedAt": _now()}})
    return {"status": "ok"}


# ── Activity ──────────────────────────────────────────────────────────────────

class ActivityRequest(BaseModel):
    email: str
    action: str
    sessionId: str | None = None
    metadata: dict = {}


@router.post("/activity/log")
def log_activity(req: ActivityRequest):
    db = get_db()
    db.activities.insert_one({
        "email": req.email,
        "action": req.action,
        "sessionId": req.sessionId,
        "metadata": req.metadata,
        "timestamp": _now(),
    })
    return {"status": "ok"}


# ── Analytics ─────────────────────────────────────────────────────────────────

@router.get("/analytics/overview")
def analytics_overview():
    db = get_db()
    total_users = db.users.count_documents({})
    total_analyses = db.activities.count_documents({"action": "QC_ANALYSIS_COMPLETED"})
    total_sessions = db.sessions.count_documents({})
    return {
        "data": {
            "totalUsers": total_users,
            "totalAnalyses": total_analyses,
            "totalSessions": total_sessions,
        }
    }


# ── Admin ─────────────────────────────────────────────────────────────────────

@router.get("/admin/users")
def list_users(limit: int = 50):
    db = get_db()
    users = list(db.users.find({}, {"_id": 0, "password": 0}).limit(limit))
    return {"data": users}


@router.get("/admin/users/{email}/activities")
def user_activities(email: str):
    db = get_db()
    acts = list(db.activities.find({"email": email}, {"_id": 0}).sort("timestamp", -1).limit(100))
    return {"data": acts}


@router.get("/admin/users/{email}/sessions")
def user_sessions(email: str):
    db = get_db()
    sessions = list(db.sessions.find({"email": email}, {"_id": 0}).sort("createdAt", -1).limit(50))
    return {"data": sessions}


@router.get("/admin/users/{email}/trends")
def user_trends(email: str, days: int = 30):
    db = get_db()
    acts = list(db.activities.find({"email": email}, {"_id": 0, "timestamp": 1, "action": 1}).sort("timestamp", -1).limit(200))
    return {"data": acts}
