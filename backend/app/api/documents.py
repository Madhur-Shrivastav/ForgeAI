from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from app.api.dependencies import get_current_user, require_project_owner
from app.core.database import get_supabase_client
from app.ingestion.service import ingest_upload

router = APIRouter(tags=["Documents"])

@router.post("/projects/{project_id}/documents")
def upload_document(project_id: str, file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    require_project_owner(project_id, user["id"])
    return ingest_upload(project_id, file)
@router.get("/projects/{project_id}/documents")
def list_documents(project_id: str, user: dict = Depends(get_current_user)):
    require_project_owner(project_id, user["id"])
    return get_supabase_client().table("documents").select("id,project_id,filename,file_type,file_size_bytes,total_pages,ingestion_status,ingestion_error,created_at").eq("project_id", project_id).order("created_at", desc=True).execute().data
@router.delete("/projects/{project_id}/documents/{document_id}", status_code=204)
def delete_document(project_id: str, document_id: str, user: dict = Depends(get_current_user)):
    require_project_owner(project_id, user["id"])
    client = get_supabase_client()
    row = client.table("documents").select("id,local_path,storage_bucket,storage_path").eq("id", document_id).eq("project_id", project_id).limit(1).execute()
    if not row.data:
        raise HTTPException(status_code=404, detail="Document not found.")
    document = row.data[0]

    # Delete metadata/chunks, then remove the original from its storage location.
    client.table("documents").delete().eq("id", document_id).eq("project_id", project_id).execute()

    bucket = document.get("storage_bucket")
    storage_path = document.get("storage_path")
    if bucket and storage_path:
        try:
            client.storage.from_(bucket).remove([storage_path])
        except Exception:
            # Metadata is already deleted; a failed object removal can be cleaned up later.
            pass

    local_path = document.get("local_path")
    if local_path:
        try:
            Path(local_path).unlink(missing_ok=True)
        except OSError:
            pass
