# app/routers/auth.py
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])

# Local starter credentials for testing (swap for DB-backed password verification as you expand)
DEMO_USERS = {
    "custodian1": {"role": "DATA_CUSTODIAN", "token": "token-custodian-123"},
    "admin1": {"role": "SYSTEM_ADMINISTRATOR", "token": "token-admin-456"},
}


class LoginRequest(BaseModel):
    username: str


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Bearer token")

    token = authorization.removeprefix("Bearer ").strip()
    for username, info in DEMO_USERS.items():
        if info["token"] == token:
            return {"username": username, "role": info["role"]}

    raise HTTPException(status_code=403, detail="Unauthorized token")


def require_role(*allowed_roles: str):
    def checker(authorization: str | None = Header(default=None)) -> dict:
        user = get_current_user(authorization)
        if user["role"] not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient role permissions")
        return user

    return checker


@router.post("/login")
def login(payload: LoginRequest):
    user = DEMO_USERS.get(payload.username)
    if not user:
        raise HTTPException(status_code=401, detail="Unknown user")
    return {
        "username": payload.username,
        "role": user["role"],
        "access_token": user["token"],
        "token_type": "bearer",
    }
