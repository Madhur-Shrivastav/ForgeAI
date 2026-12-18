from pathlib import Path
import shutil
from fastapi import APIRouter, Depends, HTTPException, status
from app.api.dependencies import get_current_user, require_project_owner
from app.core.database import get_supabase_client
from app.schemas.projects import ProjectCreate, ProjectUpdate
router = APIRouter(prefix="/projects", tags=["Projects"])
@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, user: dict = Depends(get_current_user)):
    result = get_supabase_client().table("projects").insert({"owner_id": user["id"], "name": payload.name.strip(), "description": payload.description.strip() if payload.description else None, "original_brief": payload.original_brief.strip(), "status": "draft"}).execute()
    if not result.data:
        raise HTTPException(status_code=500, detail="Project could not be created.")
    return result.data[0]
@router.get("")
def list_projects(user: dict = Depends(get_current_user)):
    return get_supabase_client().table("projects").select("id,owner_id,name,description,original_brief,status,created_at,updated_at").eq("owner_id", user["id"]).order("updated_at", desc=True).execute().data
@router.get("/{project_id}")
def get_project(project_id: str, user: dict = Depends(get_current_user)):
    return require_project_owner(project_id, user["id"])
@router.patch("/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate, user: dict = Depends(get_current_user)):
    require_project_owner(project_id, user["id"])
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No update fields supplied.")
    for key, value in updates.items():
        if isinstance(value, str):
            updates[key] = value.strip() or None
    result = get_supabase_client().table("projects").update(updates).eq("id", project_id).eq("owner_id", user["id"]).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Project not found.")
    return result.data[0]
@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, user: dict = Depends(get_current_user)):
    require_project_owner(project_id, user["id"])
    client = get_supabase_client()
    rows = (
        client.table("documents")
        .select("local_path")
        .eq("project_id", project_id)
        .execute()
    ).data
    # Delete the database project first; its foreign keys cascade to documents/chunks.
    client.table("projects").delete().eq("id", project_id).eq("owner_id", user["id"]).execute()
    for row in rows:
        try:
            Path(row["local_path"]).unlink(missing_ok=True)
        except (KeyError, OSError):
            pass
    # Remove this project's now-empty local upload directory.
    try:
        project_dir = Path(__file__).resolve().parents[2] / "storage" / "projects" / project_id
        shutil.rmtree(project_dir, ignore_errors=True)
    except OSError:
        pass
    return None
