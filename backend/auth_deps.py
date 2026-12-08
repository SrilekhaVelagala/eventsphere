from fastapi import Depends, HTTPException, status, Header, Request
from sqlalchemy.orm import Session
from typing import Optional
import time
import models
from database import get_db

ACTIVE_TOKENS: dict[str, dict] = {}  # token -> {"user_id": int, "created_at": float}
TOKEN_EXPIRY_SECONDS = 8 * 60 * 60  # 8 hours


def revoke_user_tokens(user_id: int, keep_token: Optional[str] = None):
    """
    Revokes active tokens belonging to user_id.
    If keep_token is provided, that specific token is preserved.
    """
    for tok, data in list(ACTIVE_TOKENS.items()):
        uid = data.get("user_id") if isinstance(data, dict) else data
        if uid == user_id:
            if keep_token and tok == keep_token:
                continue
            ACTIVE_TOKENS.pop(tok, None)


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> models.User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login required. Please sign in again."
        )
    token = authorization.split("Bearer ", 1)[1].strip()
    data = ACTIVE_TOKENS.get(token)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login required. Please sign in again."
        )
    user_id = data.get("user_id") if isinstance(data, dict) else data
    created_at = data.get("created_at") if isinstance(data, dict) else None
    if created_at is not None and (time.time() - created_at > TOKEN_EXPIRY_SECONDS):
        ACTIVE_TOKENS.pop(token, None)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login required. Please sign in again."
        )
    user = db.get(models.User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login required. Please sign in again."
        )

    if user.must_change_password:
        path = request.url.path.rstrip("/")
        method = request.method.upper()
        if not ((method == "POST" and path == "/api/change-password") or (method == "POST" and path == "/api/logout")):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must change your password first."
            )

    return user


def require_roles(*allowed_roles: str):
    def role_checker(current_user: models.User = Depends(get_current_user)) -> models.User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to do this."
            )
        return current_user
    return role_checker


get_current_admin_user = require_roles("Admin")
