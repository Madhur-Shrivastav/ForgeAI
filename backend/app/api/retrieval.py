import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.dependencies import get_current_user, require_project_owner
from app.core.database import get_supabase_client
from app.ingestion.embeddings import embed_texts

router = APIRouter(prefix="/projects", tags=["Retrieval"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    match_count: int = Field(default=5, ge=1, le=20)
    similarity_threshold: float = Field(default=0.0, ge=0.0, le=1.0)


@router.post("/{project_id}/search")
def search_documents(
    project_id: str,
    payload: SearchRequest,
    user: dict = Depends(get_current_user),
):
    # Verify ownership in the API before using the backend-only service role.
    require_project_owner(project_id, user["id"])

    vector = embed_texts([payload.query])[0]
    vector_literal = "[" + ",".join(f"{value:.8f}" for value in vector) + "]"

    result = get_supabase_client().rpc(
        "match_project_chunks_for_owner",
        {
            "p_project_id": project_id,
            "p_owner_id": user["id"],
            "p_query_embedding": vector_literal,
            "p_match_count": payload.match_count,
            "p_similarity_threshold": payload.similarity_threshold,
        },
    ).execute()

    return result.data
