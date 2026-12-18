import hashlib
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.core.database import get_supabase_client
from app.ingestion.chunker import chunk_text
from app.ingestion.embeddings import embed_texts
from app.ingestion.extractors import SUPPORTED_EXTENSIONS, extract_text_from_bytes


def _vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in values) + "]"


def ingest_upload(project_id: str, upload: UploadFile) -> dict:
    filename = Path(upload.filename or "").name
    suffix = Path(filename).suffix.lower()

    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Supported file types: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    raw = upload.file.read(settings.max_upload_size_mb * 1024 * 1024 + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(raw) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"Maximum upload size is {settings.max_upload_size_mb} MB.",
        )

    digest = hashlib.sha256(raw).hexdigest()
    client = get_supabase_client()

    duplicate = (
        client.table("documents")
        .select("id")
        .eq("project_id", project_id)
        .eq("file_hash", digest)
        .limit(1)
        .execute()
    )
    if duplicate.data:
        raise HTTPException(
            status_code=409,
            detail="This document is already uploaded to the project.",
        )

    document_id = str(uuid4())
    storage_path = f"{project_id}/{document_id}/{filename}"
    content_type = upload.content_type or "application/octet-stream"
    uploaded_to_storage = False
    metadata_inserted = False

    row = {
        "id": document_id,
        "project_id": project_id,
        "filename": filename,
        "file_type": suffix.lstrip("."),
        # local_path is retained as NULL for compatibility with the existing schema.
        "local_path": None,
        "storage_bucket": settings.supabase_storage_bucket,
        "storage_path": storage_path,
        "file_hash": digest,
        "file_size_bytes": len(raw),
        "ingestion_status": "processing",
    }

    try:
        # Store the original file in the private Supabase Storage bucket.
        client.storage.from_(settings.supabase_storage_bucket).upload(
            path=storage_path,
            file=raw,
            file_options={
                "content-type": content_type,
                "upsert": "false",
            },
        )
        uploaded_to_storage = True

        created = client.table("documents").insert(row).execute()
        if not created.data:
            raise RuntimeError("Document metadata insert returned no row.")
        metadata_inserted = True

        # Extract directly from uploaded bytes; no local copy is created.
        extracted, page_count = extract_text_from_bytes(raw, suffix)
        if not extracted.strip():
            raise ValueError("No readable text could be extracted.")

        chunks = chunk_text(extracted)
        if not chunks:
            raise ValueError("No text chunks were created.")

        vectors = embed_texts([item["content"] for item in chunks])
        if (
            len(chunks) != len(vectors)
            or any(len(vector) != 384 for vector in vectors)
        ):
            raise RuntimeError(
                "Chunking or 384-dimensional embedding generation failed."
            )

        rows = [
            {
                "document_id": document_id,
                "chunk_index": item["chunk_index"],
                "content": item["content"],
                "embedding": _vector_literal(vector),
                "metadata": item["metadata"],
                "token_count": item["token_count"],
            }
            for item, vector in zip(chunks, vectors)
        ]

        for offset in range(0, len(rows), 50):
            client.table("document_chunks").insert(
                rows[offset : offset + 50]
            ).execute()

        updated = (
            client.table("documents")
            .update(
                {
                    "total_pages": page_count,
                    "ingestion_status": "completed",
                    "ingestion_error": None,
                }
            )
            .eq("id", document_id)
            .execute()
        )

        return {
            "document": updated.data[0]
            if updated.data
            else {**row, "ingestion_status": "completed"},
            "chunks_created": len(chunks),
        }

    except Exception as exc:
        if metadata_inserted:
            try:
                client.table("documents").update(
                    {
                        "ingestion_status": "failed",
                        "ingestion_error": str(exc)[:1000],
                    }
                ).eq("id", document_id).execute()
            except Exception:
                pass
        elif uploaded_to_storage:
            # Avoid leaving an orphaned Storage object if metadata creation failed.
            try:
                client.storage.from_(settings.supabase_storage_bucket).remove(
                    [storage_path]
                )
            except Exception:
                pass

        if isinstance(exc, HTTPException):
            raise

        raise HTTPException(
            status_code=500,
            detail=f"Document ingestion failed: {str(exc)[:300]}",
        ) from exc
