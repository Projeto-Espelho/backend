from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User
from app.repositories.user_repository import create_user, get_user_by_email
from app.schemas.user import UserCreate


def register_user(db: Session, data: UserCreate) -> User:
    email = str(data.email).lower()
    existing_user = get_user_by_email(db, email)

    if existing_user is not None:
        raise ValueError("Email already registered")

    user = User(
        name=data.name,
        email=email,
        password_hash=hash_password(data.password),
        phone=data.phone,
    )
    
    return create_user(db, user)
