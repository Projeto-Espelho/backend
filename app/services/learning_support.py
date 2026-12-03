"""Transaction boundary and shared primitives for authenticated learning operations."""
from datetime import datetime, timezone
from functools import wraps
import hashlib
import json
from sqlalchemy import select
from app.core.errors import DevelopmentError
from app.models.user import User


def now():
    return datetime.now(timezone.utc)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str).encode()).hexdigest()


def lock_user(db, user_id):
    if db.scalar(select(User.id).where(User.id == user_id).with_for_update()) is None:
        raise DevelopmentError("User not found", 404)


def transactional(function):
    """Serialize writes for a user, including cross-domain completion effects."""
    @wraps(function)
    def wrapped(db, user_id, *args, **kwargs):
        try:
            lock_user(db, user_id)
            result = function(db, user_id, *args, **kwargs)
            db.commit()
            return result
        except Exception:
            db.rollback()
            raise
    return wrapped
