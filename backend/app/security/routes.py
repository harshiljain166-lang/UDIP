from app.core.config import settings

from fastapi import APIRouter, Depends, HTTPException, Header, Request
from collections import deque
from threading import Lock
from time import monotonic
import math
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models import User
from app.security.database_models import (
    UserCredential, UserRoleAssignment, AuditEvent
)
from app.security.schemas import (
    SetupPasswordRequest, LoginRequest, RoleAssignmentRequest
)
from app.security.service import (
    hash_password, verify_password, create_access_token,
    get_current_user, require_any_role, get_user_roles, ROLES
)

router = APIRouter(prefix="/api/v1/security", tags=["Security and Authentication"])

# Single-process login protection: 10 attempts per IP per 60 seconds.
_LOGIN_WINDOW_SECONDS = 60
_LOGIN_MAX_ATTEMPTS = 10
_LOGIN_ATTEMPTS = {}
_LOGIN_ATTEMPTS_LOCK = Lock()
_LOGIN_MAX_TRACKED_IPS = 10000


def enforce_login_rate_limit(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    now = monotonic()

    with _LOGIN_ATTEMPTS_LOCK:
        attempts = _LOGIN_ATTEMPTS.get(client_ip)

        if attempts is None:
            if len(_LOGIN_ATTEMPTS) >= _LOGIN_MAX_TRACKED_IPS:
                expired_before = now - _LOGIN_WINDOW_SECONDS
                for ip, history in list(_LOGIN_ATTEMPTS.items()):
                    while history and history[0] <= expired_before:
                        history.popleft()
                    if not history:
                        _LOGIN_ATTEMPTS.pop(ip, None)

            if len(_LOGIN_ATTEMPTS) >= _LOGIN_MAX_TRACKED_IPS:
                raise HTTPException(
                    status_code=503,
                    detail="Login protection is temporarily unavailable.",
                )

            attempts = deque()
            _LOGIN_ATTEMPTS[client_ip] = attempts

        cutoff = now - _LOGIN_WINDOW_SECONDS
        while attempts and attempts[0] <= cutoff:
            attempts.popleft()

        if len(attempts) >= _LOGIN_MAX_ATTEMPTS:
            retry_after = max(
                1,
                math.ceil(_LOGIN_WINDOW_SECONDS - (now - attempts[0])),
            )
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )

        attempts.append(now)




def write_audit(db, actor_id, action, target_type, target_id=None,
                outcome="success", details=None, request=None):
    event = AuditEvent(
        actor_user_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        outcome=outcome,
        details=details or {},
        ip_address=request.client.host if request and request.client else None,
        user_agent=request.headers.get("user-agent", "")[:500] if request else None,
    )
    db.add(event)


@router.post("/setup-password")
def setup_password(
    payload: SetupPasswordRequest,
    request: Request,
    x_setup_secret: str = Header(...),
    db: Session = Depends(get_db),
):
    expected = settings.UDIP_SETUP_SECRET
    if not expected or not __import__("hmac").compare_digest(x_setup_secret, expected):
        raise HTTPException(status_code=403, detail="Invalid setup secret.")

    user = db.query(User).filter(User.username == payload.username).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Existing UDIP user not found.")

    if db.get(UserCredential, user.id):
        raise HTTPException(status_code=409, detail="Credentials already configured.")

    credential = UserCredential(
        user_id=user.id,
        password_hash=hash_password(payload.password),
    )
    db.add(credential)

    admin_exists = db.query(UserRoleAssignment).filter(
        UserRoleAssignment.role == "admin"
    ).first()

    role = "viewer" if admin_exists else "admin"
    db.add(UserRoleAssignment(user_id=user.id, role=role))

    write_audit(
        db, user.id, "auth.password_setup", "user", user.id,
        details={"initial_role": role}, request=request
    )
    db.commit()

    return {
        "message": "Password configured successfully.",
        "assigned_role": role,
        "next_step": "Login to obtain an access token."
    }


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    enforce_login_rate_limit(request)

    user = db.query(User).filter(User.username == payload.username).first()
    credential = db.get(UserCredential, user.id) if user else None

    if (
        user is None or credential is None or not credential.is_active
        or not verify_password(payload.password, credential.password_hash)
    ):
        write_audit(
            db, user.id if user else None, "auth.login", "user",
            user.id if user else None, outcome="failure",
            details={"reason": "invalid_credentials"}, request=request
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    from datetime import datetime, timezone
    credential.last_login_at = datetime.now(timezone.utc)

    roles = get_user_roles(db, user.id)
    write_audit(db, user.id, "auth.login", "user", user.id, request=request)
    db.commit()

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "expires_in": 1800,
        "user": {
            "id": user.id,
            "username": user.username,
            "roles": roles,
        }
    }


@router.get("/me")
def who_am_i(user=Depends(get_current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "roles": user.security_roles,
    }


@router.post("/roles")
def assign_role(
    payload: RoleAssignmentRequest,
    request: Request,
    user=Depends(require_any_role("admin")),
    db: Session = Depends(get_db),
):
    if payload.role not in ROLES:
        raise HTTPException(status_code=422, detail="Unknown role.")

    target = db.get(User, payload.user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")

    existing = db.query(UserRoleAssignment).filter(
        UserRoleAssignment.user_id == payload.user_id,
        UserRoleAssignment.role == payload.role,
    ).first()

    if existing is None:
        db.add(UserRoleAssignment(
            user_id=payload.user_id,
            role=payload.role,
            assigned_by=user.id,
        ))

    write_audit(
        db, user.id, "security.role_assign", "user", target.id,
        details={"role": payload.role}, request=request
    )
    db.commit()

    return {"message": "Role assignment processed.", "user_id": target.id, "role": payload.role}
