from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.database import get_supabase_client
from app.core.security import create_access_token, hash_password, verify_password
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserPublic

router = APIRouter(prefix="/auth", tags=["Authentication"])

def _response(user: dict) -> AuthResponse:
    return AuthResponse(access_token=create_access_token(user["id"]), expires_in=settings.access_token_expire_minutes * 60, user=UserPublic(id=str(user["id"]), email=user["email"], full_name=user.get("full_name")))

@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest):
    client = get_supabase_client()
    email = str(payload.email).strip().lower()
    if client.table("app_users").select("id").ilike("email", email).limit(1).execute().data:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    try:
        result = client.table("app_users").insert({"email": email, "password_hash": hash_password(payload.password), "full_name": payload.full_name.strip()}).execute()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Could not create account.") from exc
    if not result.data:
        raise HTTPException(status_code=500, detail="Account creation failed.")
    return _response(result.data[0])

@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest):
    client = get_supabase_client()
    email = str(payload.email).strip().lower()
    result = client.table("app_users").select("id,email,password_hash,full_name,is_active").ilike("email", email).limit(1).execute()
    if not result.data:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    user = result.data[0]
    if not user["is_active"] or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    client.table("app_users").update({"last_login_at": datetime.now(timezone.utc).isoformat()}).eq("id", user["id"]).execute()
    return _response(user)

@router.get("/me", response_model=UserPublic)
def me(user: dict = Depends(get_current_user)):
    return UserPublic(id=str(user["id"]), email=user["email"], full_name=user.get("full_name"))
