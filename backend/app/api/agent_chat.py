from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.dependencies import get_current_user, require_project_owner
from app.core.database import get_supabase_client
from app.services.agent_runtime import run_agent_chat

router = APIRouter(prefix="/projects/{project_id}/agents", tags=["Agent Chat"])


class ChatMessage(BaseModel):
    message: str = Field(min_length=1, max_length=6000)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=8)
    conversation_id: str | None = None


def _get_or_create_conversation(
    db, project_id: str, agent_id: str, version_id: str, user_id: str,
    conversation_id: str | None,
) -> dict:
    if conversation_id:
        rows = (
            db.table("conversations")
            .select("id,user_id,project_id,agent_id,agent_version_id")
            .eq("id", conversation_id)
            .eq("user_id", user_id)
            .eq("project_id", project_id)
            .eq("agent_id", agent_id)
            .eq("agent_version_id", version_id)
            .limit(1).execute().data or []
        )
        if not rows:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return rows[0]

    rows = (
        db.table("conversations")
        .select("id,user_id,project_id,agent_id,agent_version_id")
        .eq("user_id", user_id)
        .eq("project_id", project_id)
        .eq("agent_id", agent_id)
        .eq("agent_version_id", version_id)
        .order("updated_at", desc=True)
        .limit(1).execute().data or []
    )
    if rows:
        return rows[0]

    created = db.table("conversations").insert({
        "user_id": user_id,
        "project_id": project_id,
        "agent_id": agent_id,
        "agent_version_id": version_id,
        "title": "New conversation",
    }).execute().data or []
    if not created:
        raise HTTPException(status_code=500, detail="Could not create conversation.")
    return created[0]


@router.get("/{agent_id}/versions/{agent_version_id}/conversation")
def get_latest_conversation(
    project_id: str,
    agent_id: str,
    agent_version_id: str,
    user: dict = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    db = get_supabase_client()
    conversations = (
        db.table("conversations")
        .select("id,title,created_at,updated_at")
        .eq("user_id", user["id"])
        .eq("project_id", project_id)
        .eq("agent_id", agent_id)
        .eq("agent_version_id", agent_version_id)
        .order("updated_at", desc=True)
        .limit(1).execute().data or []
    )
    if not conversations:
        return {"conversation_id": None, "messages": []}

    conversation = conversations[0]
    messages = (
        db.table("messages")
        .select("id,role,content,sources,created_at")
        .eq("conversation_id", conversation["id"])
        .order("created_at")
        .execute().data or []
    )
    return {"conversation_id": conversation["id"], "messages": messages}


@router.post("/{agent_id}/versions/{agent_version_id}/chat")
def chat_with_agent(
    project_id: str,
    agent_id: str,
    agent_version_id: str,
    payload: ChatMessage,
    user: dict = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    db = get_supabase_client()

    try:
        conversation = _get_or_create_conversation(
            db, project_id, agent_id, agent_version_id, user["id"],
            payload.conversation_id,
        )
        db.table("messages").insert({
            "conversation_id": conversation["id"],
            "role": "user",
            "content": payload.message.strip(),
            "sources": [],
            "metadata": {},
        }).execute()

        result = run_agent_chat(
            project_id=project_id,
            owner_id=user["id"],
            agent_id=agent_id,
            agent_version_id=agent_version_id,
            message=payload.message,
            history=payload.history,
        )

        db.table("messages").insert({
            "conversation_id": conversation["id"],
            "role": "assistant",
            "content": result["answer"],
            "sources": result.get("retrieved_sources") or [],
            "metadata": {
                "agent_version_id": agent_version_id,
                "version_number": result.get("version_number"),
            },
        }).execute()

        # The messages insert is the durable record; update the conversation title
        # only while it still has the default title.
        db.table("conversations").update({
            "title": payload.message.strip()[:80],
        }).eq("id", conversation["id"]).eq("title", "New conversation").execute()

        result["conversation_id"] = conversation["id"]
        return result
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent chat failed: {str(exc)[:500]}") from exc
