from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_current_user, require_project_owner
from app.core.database import get_supabase_client
from app.services.agent_generator import generate_project_agent

router = APIRouter(prefix="/projects/{project_id}/agents", tags=["Agents"])


@router.post("/generate")
def generate_agent(project_id: str, user: dict = Depends(get_current_user)):
    require_project_owner(project_id, user["id"])
    try:
        return generate_project_agent(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent generation failed: {str(exc)[:500]}") from exc


@router.get("")
def list_agents(project_id: str, user: dict = Depends(get_current_user)):
    require_project_owner(project_id, user["id"])
    db = get_supabase_client()
    agents = db.table("agents").select("id,name,description,status,active_version_id,created_at,updated_at").eq("project_id", project_id).order("created_at", desc=True).execute().data or []
    for agent in agents:
        versions = db.table("agent_versions").select("id,version_number,status,evaluation_score,created_at,definition").eq("agent_id", agent["id"]).order("version_number", desc=True).execute().data or []
        agent["versions"] = versions
    return agents
