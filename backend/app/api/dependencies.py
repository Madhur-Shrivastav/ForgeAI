import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from app.core.database import get_supabase_client
from app.core.security import decode_access_token
_bearer = HTTPBearer(auto_error=False)

def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        user_id = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid or expired access token.")
    result = get_supabase_client().table("app_users").select("id,email,full_name,is_active").eq("id", str(user_id)).limit(1).execute()
    if not result.data:
        raise HTTPException(status_code=401, detail="User account not found.")
    user = result.data[0]
    if not user["is_active"]:
        raise HTTPException(status_code=403, detail="Account is inactive.")
    return user

def require_project_owner(project_id: str, user_id: str) -> dict:
    result = get_supabase_client().table("projects").select("id,owner_id,name,description,original_brief,status,created_at,updated_at").eq("id", project_id).eq("owner_id", user_id).limit(1).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Project not found.")
    return result.data[0]
