import json
import re
from typing import Any

from app.core.database import get_supabase_client
from app.core.llm import generate_text


def _extract_json(raw: str) -> dict[str, Any]:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise ValueError("Gemini did not return valid JSON for groundability review.")
        result = json.loads(match.group(0))
    if not isinstance(result, dict):
        raise ValueError("Groundability review must be a JSON object.")
    return result


def review_project_groundability(project_id: str) -> dict[str, Any]:
    client = get_supabase_client()

    requirements_result = (
        client.table("requirements")
        .select("id,version,scope,audience,tone,must_answer,must_refuse,groundability_report,clarifying_answers")
        .eq("project_id", project_id)
        .order("version", desc=True)
        .limit(1)
        .execute()
    )
    if not requirements_result.data:
        raise ValueError("Complete the requirements interview before reviewing groundability.")
    requirement_row = requirements_result.data[0]

    documents_result = (
        client.table("documents")
        .select("id,filename,file_type,ingestion_status,ingestion_error")
        .eq("project_id", project_id)
        .order("created_at")
        .execute()
    )
    documents = documents_result.data or []
    completed_docs = [doc for doc in documents if doc.get("ingestion_status") == "completed"]
    if not completed_docs:
        raise ValueError("Upload and successfully process at least one knowledge document first.")

    doc_ids = [doc["id"] for doc in completed_docs]
    chunks_result = (
        client.table("document_chunks")
        .select("document_id,chunk_index,content,metadata")
        .in_("document_id", doc_ids)
        .order("document_id")
        .order("chunk_index")
        .limit(100)
        .execute()
    )
    chunks = chunks_result.data or []
    if not chunks:
        raise ValueError("No indexed document chunks were found for this project.")

    names = {doc["id"]: doc["filename"] for doc in completed_docs}
    evidence = []
    for chunk in chunks:
        evidence.append({
            "source": names.get(chunk["document_id"], "Unknown document"),
            "chunk_index": chunk.get("chunk_index"),
            "content": (chunk.get("content") or "")[:1800],
        })

    requirements = {
        "scope": requirement_row.get("scope") or [],
        "audience": requirement_row.get("audience"),
        "tone": requirement_row.get("tone"),
        "must_answer": requirement_row.get("must_answer") or [],
        "must_refuse": requirement_row.get("must_refuse") or [],
        "clarifying_answers": requirement_row.get("clarifying_answers") or [],
        "captured_details": requirement_row.get("groundability_report") or {},
    }

    prompt = f"""
You are ForgeAI's document-groundability auditor.
Compare the captured agent requirements against ONLY the supplied source excerpts.
Do not assume that a requirement is supported merely because it is sensible.
For each requirement, classify it as exactly one of:
- supported: source excerpts directly establish it
- partially_supported: excerpts support only part of it or leave material conditions unclear
- unsupported: no supplied excerpt establishes it
For requirements about security, authentication, user roles, permissions, or confidentiality,
do not treat a policy statement or user requirement as proof that the application implements
that control. Mark implementation controls unsupported unless the excerpts explicitly prove
the implementation. Distinguish policy/document coverage from application capability.
Cite evidence using the exact source filename and chunk_index supplied below.
Identify contradictions, missing facts, and risks. Do not invent facts.
Return ONLY valid JSON with this structure:
{{
  "overall_status": "ready|needs_attention|insufficient_evidence",
  "summary": "short explanation",
  "requirements": [
    {{
      "requirement": "requirement text",
      "status": "supported|partially_supported|unsupported",
      "evidence": [{{"source": "filename", "chunk_index": 0, "quote_or_summary": "brief support"}}],
      "gap": "what is missing, or empty string",
      "recommendation": "practical next step"
    }}
  ],
  "unsupported_claims_to_avoid": ["..."],
  "risks": ["..."],
  "recommended_agent_constraints": ["..."]
}}
Include every must_answer item, every must_refuse item, and each scope item in the review.
For must_refuse items, evaluate whether the documents establish the relevant policy or whether
the item is an application-security requirement that needs backend enforcement.

CAPTURED REQUIREMENTS:
{json.dumps(requirements, ensure_ascii=False)}

SOURCE DOCUMENT EXCERPTS:
{json.dumps(evidence, ensure_ascii=False)}
"""
    report = _extract_json(generate_text(
        prompt,
        temperature=0.1,
        response_mime_type="application/json",
    ))

    allowed_overall = {"ready", "needs_attention", "insufficient_evidence"}
    if report.get("overall_status") not in allowed_overall:
        report["overall_status"] = "needs_attention"
    if not isinstance(report.get("requirements"), list):
        raise ValueError("Groundability report is missing its requirements list.")

    report["reviewed_documents"] = [
        {"filename": doc["filename"], "document_id": doc["id"]}
        for doc in completed_docs
    ]
    report["reviewed_chunk_count"] = len(chunks)

    existing = requirement_row.get("groundability_report") or {}
    if not isinstance(existing, dict):
        existing = {}
    updated_report = {**existing, "document_groundability": report}

    client.table("requirements").update(
        {"groundability_report": updated_report}
    ).eq("id", requirement_row["id"]).execute()

    return {
        "requirements_version": requirement_row["version"],
        "report": report,
    }
