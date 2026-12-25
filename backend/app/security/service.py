from app.core.config import settings
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models import User
from app.security.database_models import UserCredential, UserRoleAssignment

password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)

ROLES = {"admin", "data_steward", "analyst", "viewer"}

PERMISSIONS = {
    "admin": {"*"},
    "data_steward": {
        "dataset:read", "dataset:write", "dataset:classify",
        "dataset:grant", "analytics:run", "cleaning:run",
        "integration:run", "workflow:run", "interpretation:run",
        "quality:run", "representation:run", "audit:read",
        "retention:manage",
    },
    "analyst": {
        "dataset:read", "analytics:run", "cleaning:run",
        "integration:run", "workflow:run", "interpretation:run",
        "quality:run", "representation:run",
    },
    "viewer": {"dataset:read"},
}


def get_secret():
    secret = settings.UDIP_JWT_SECRET
    if not secret or len(secret) < 32:
        raise HTTPException(
            status_code=503,
            detail="UDIP_JWT_SECRET must contain at least 32 characters."
        )
    return secret


def hash_password(password: str):
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")
    return password_hash.hash(password)


def verify_password(password: str, hashed: str):
    return password_hash.verify(password, hashed)


def create_access_token(user_id: int):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=30),
        "type": "access",
    }
    return jwt.encode(payload, get_secret(), algorithm="HS256")


def get_user_roles(db: Session, user_id: int):
    return [
        item.role for item in db.query(UserRoleAssignment)
        .filter(UserRoleAssignment.user_id == user_id).all()
    ]


def has_permission(roles, permission):
    return any(
        role == "admin"
        or permission in PERMISSIONS.get(role, set())
        or "*" in PERMISSIONS.get(role, set())
        for role in roles
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
):
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Valid bearer token required.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            get_secret(),
            algorithms=["HS256"],
            options={"require": ["exp", "iat", "sub"]},
        )
        if payload.get("type") != "access":
            raise unauthorized
        user_id = int(payload["sub"])
    except HTTPException:
        raise
    except Exception:
        raise unauthorized

    user = db.get(User, user_id)
    credential = db.get(UserCredential, user_id)

    if user is None or credential is None or not credential.is_active:
        raise unauthorized

    user.security_roles = get_user_roles(db, user_id)
    if not user.security_roles:
        user.security_roles = ["viewer"]

    return user


def require_permission(permission: str):
    def dependency(user=Depends(get_current_user)):
        if not has_permission(user.security_roles, permission):
            raise HTTPException(
                status_code=403,
                detail="Insufficient permissions."
            )
        return user
    return dependency


def require_any_role(*allowed_roles):
    def dependency(user=Depends(get_current_user)):
        if not set(user.security_roles).intersection(allowed_roles):
            raise HTTPException(status_code=403, detail="Role not permitted.")
        return user
    return dependency
