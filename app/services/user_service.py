from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import create_user, get_user_by_email
from app.schemas.user import UserCreate, UserLogin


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


def authenticate_user(db: Session, data: UserLogin) -> User:
    
    email = str(data.email).lower()
    
    user = get_user_by_email(db, email)
    
    if user is None:
        raise ValueError("Invalid email or password")
    
    if not verify_password(data.password, user.password_hash):
        raise ValueError("Invalid email or password")
    
    return user
