"""
MongoDB Atlas connection and user storage for Hypertension app.
Set MONGODB_URI in .env (e.g. mongodb+srv://user:pass@cluster.mongodb.net/).
"""
import os
from datetime import datetime
from typing import Any

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
except ImportError:
    pass

MONGODB_URI = os.environ.get("MONGODB_URI", "").strip()
DB_NAME = os.environ.get("MONGODB_DB_NAME", "hypertension_app")
USERS_COLLECTION = "users"
ASSESSMENTS_COLLECTION = "assessments"
DAILY_REPORTS_COLLECTION = "daily_reports"

_client = None


def get_db():
    """Get MongoDB database. Returns None if MONGODB_URI is not set."""
    global _client
    if not MONGODB_URI:
        return None
    try:
        from pymongo import MongoClient
        if _client is None:
            _client = MongoClient(MONGODB_URI)
        return _client[DB_NAME]
    except Exception as e:
        print(f"MongoDB connection error: {e}")
        return None


def upsert_user(google_id: str, email: str | None, name: str | None, picture: str | None) -> dict[str, Any] | None:
    """
    Insert or update user by google_id. Sets last_login and created_at.
    Returns the stored user document (with _id as string) or None on error.
    """
    db = get_db()
    if not db:
        return None
    coll = db[USERS_COLLECTION]
    now = datetime.utcnow()
    try:
        coll.update_one(
            {"google_id": google_id},
            {
                "$set": {
                    "google_id": google_id,
                    "email": email or "",
                    "name": name or "",
                    "picture": picture or "",
                    "last_login": now,
                    "updated_at": now,
                },
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
        )
        result = coll.find_one({"google_id": google_id})
        if result is None:
            return None
        out = dict(result)
        out["id"] = str(result["_id"])
        out.pop("_id", None)
        return out
    except Exception as e:
        print(f"MongoDB upsert_user error: {e}")
        return None


def get_user_by_google_id(google_id: str) -> dict[str, Any] | None:
    """Get user document by google_id. Returns dict with id (str) or None."""
    db = get_db()
    if not db:
        return None
    try:
        doc = db[USERS_COLLECTION].find_one({"google_id": google_id})
        if not doc:
            return None
        out = dict(doc)
        out["id"] = str(doc["_id"])
        out.pop("_id", None)
        return out
    except Exception as e:
        print(f"MongoDB get_user error: {e}")
        return None


def save_assessment(
    user_id: str,
    form_data: dict[str, str],
    stage_name: str,
    confidence: float,
    recommendation: dict[str, Any],
    gemini_suggestions: str | None,
) -> bool:
    """
    Store an assessment result in MongoDB (when user is signed in).
    Returns True on success, False on error or if DB not configured.
    """
    db = get_db()
    if not db:
        return False
    coll = db[ASSESSMENTS_COLLECTION]
    now = datetime.utcnow()
    try:
        coll.insert_one({
            "user_id": user_id,
            "form_data": form_data,
            "stage_name": stage_name,
            "confidence": confidence,
            "recommendation": recommendation,
            "gemini_suggestions": gemini_suggestions,
            "created_at": now,
        })
        return True
    except Exception as e:
        print(f"MongoDB save_assessment error: {e}")
        return False


def get_assessments_by_user_id(user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    """
    Get user's assessments sorted by created_at descending.
    Returns list of dicts with stage_name, form_data, confidence, created_at, etc.
    """
    db = get_db()
    if not db:
        return []
    try:
        cursor = (
            db[ASSESSMENTS_COLLECTION]
            .find({"user_id": user_id})
            .sort("created_at", -1)
            .limit(limit)
        )
        out = []
        for doc in cursor:
            d = dict(doc)
            d["id"] = str(doc["_id"])
            d.pop("_id", None)
            if "created_at" in d and hasattr(d["created_at"], "isoformat"):
                d["created_at"] = d["created_at"].isoformat()
            out.append(d)
        return out
    except Exception as e:
        print(f"MongoDB get_assessments error: {e}")
        return []


def get_daily_report(user_id: str, date_str: str) -> dict[str, Any] | None:
    """Get cached daily report for user_id and date (YYYY-MM-DD). Returns None if not found."""
    db = get_db()
    if not db:
        return None
    try:
        doc = db[DAILY_REPORTS_COLLECTION].find_one({"user_id": user_id, "date": date_str})
        if not doc:
            return None
        out = dict(doc)
        out["id"] = str(doc["_id"])
        out.pop("_id", None)
        return out
    except Exception as e:
        print(f"MongoDB get_daily_report error: {e}")
        return None


def save_daily_report(
    user_id: str,
    date_str: str,
    level: str,
    daily_report: str,
    medication: str,
    diet: str,
) -> bool:
    """Save or replace daily report for user_id and date (YYYY-MM-DD)."""
    db = get_db()
    if not db:
        return False
    try:
        db[DAILY_REPORTS_COLLECTION].update_one(
            {"user_id": user_id, "date": date_str},
            {
                "$set": {
                    "level": level,
                    "daily_report": daily_report,
                    "medication": medication,
                    "diet": diet,
                    "updated_at": datetime.utcnow(),
                }
            },
            upsert=True,
        )
        return True
    except Exception as e:
        print(f"MongoDB save_daily_report error: {e}")
        return False
