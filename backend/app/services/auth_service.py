from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User


def register_user(db: Session, username: str, password: str) -> User:
    existing = db.scalar(select(User).where(User.username == username))
    if existing:
        raise ValueError("USERNAME_TAKEN")

    user = User(username=username, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, username: str, password: str) -> str:
    user = db.scalar(select(User).where(User.username == username))
    if not user:
        raise ValueError("INVALID_CREDENTIALS")
    if not verify_password(password, user.password_hash):
        raise ValueError("INVALID_CREDENTIALS")
    return create_access_token(str(user.id))
