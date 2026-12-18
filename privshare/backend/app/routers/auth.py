from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])
bearer_scheme = HTTPBearer()

DEMO_USERS = {
    "custodian1": {"role": "DATA_CUSTODIAN", "token": "token-custodian-123"},
    "admin1": {"role": "SYSTEM_ADMINISTRATOR", "token": "token-admin-456"},
}


class LoginRequest(BaseModel):
    username: str


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    token = credentials.credentials
    for username, info in DEMO_USERS.items():
        if info["token"] == token:
            return {"username": username, "role": info["role"]}

    raise HTTPException(status_code=403, detail="Unauthorized token")


def require_role(*allowed_roles: str):
    def checker(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient role permissions")
        return current_user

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
