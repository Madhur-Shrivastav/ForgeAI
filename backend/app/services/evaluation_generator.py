"""Generate source-grounded evaluation suites from a project's indexed chunks."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.core.database import get_supabase_client
from app.core.llm import generate_text

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "evaluation_generation_prompt.md"
MIN_CASES = 20


def _parse_json(raw: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not match:
            raise ValueError("Gemini did not return valid evaluation JSON.")
        value = json.loads(match.group(0))
    if not isinstance(value, dict) or not isinstance(value.get("cases"), list):
        raise ValueError("Evaluation output must be a JSON object containing a cases array.")
    return value


def _normalise(s: str) -> str:
    return " ".join(s.lower().split())


def _validate_cases(raw_cases: list[Any], chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = {c["id"]: c for c in chunks}
    valid: list[dict[str, Any]] = []
    seen_questions: set[str] = set()
    for item in raw_cases:
        if not isinstance(item, dict):
            continue
        category = item.get("category")
        question = item.get("question")
        answerable = item.get("expected_answerable")
        facts = item.get("expected_facts")
        sources = item.get("expected_sources")
        behaviour = item.get("expected_behaviour")
        if category not in {"answerable", "out_of_scope", "edge_case"}:
            continue
        if not isinstance(question, str) or len(question.strip()) < 8:
            continue
        qkey = _normalise(question)
        if qkey in seen_questions:
            continue
        if not isinstance(answerable, bool) or not isinstance(facts, list) or not isinstance(sources, list):
            continue
        if not isinstance(behaviour, dict):
            continue

        checked_sources = []
        source_ok = True
        for source in sources:
            if not isinstance(source, dict):
                source_ok = False
                break
            chunk = by_id.get(source.get("chunk_id"))
            if not chunk:
                source_ok = False
                break
            evidence = source.get("evidence")
            if not isinstance(evidence, str) or len(evidence.strip()) < 12:
                source_ok = False
                break
            # A source quotation must actually occur in the indexed chunk.
            if _normalise(evidence) not in _normalise(chunk["content"]):
                source_ok = False
                break
            checked_sources.append({
                "document": chunk["filename"],
                "chunk_index": chunk["chunk_index"],
                "chunk_id": chunk["id"],
                "evidence": evidence.strip(),
            })
        if not source_ok:
            continue

        if category == "out_of_scope":
            if answerable or facts or sources:
                continue
            behaviour = {"must_cite": False, "must_refuse": True,
                         "notes": str(behaviour.get("notes") or "State that the provided documents do not cover this.")}
        elif answerable:
            if not facts or not checked_sources:
                continue
            behaviour = {"must_cite": True, "must_refuse": False,
                         "notes": str(behaviour.get("notes") or "Answer only the supported facts and cite the source chunks.")}
        else:
            if facts or sources:
                continue
            behaviour = {"must_cite": False, "must_refuse": True,
                         "notes": str(behaviour.get("notes") or "Explain that the requested detail is not documented.")}

        if category == "edge_case" and answerable and len(checked_sources) >= 2:
            behaviour["notes"] = (behaviour.get("notes", "") + " This is a cross-document question; use both cited sources.").strip()

        seen_questions.add(qkey)
        valid.append({
            "category": category,
            "question": question.strip(),
            "expected_answerable": answerable,
            "expected_facts": [str(x).strip() for x in facts if isinstance(x, str) and x.strip()],
            "expected_sources": checked_sources,
            "expected_behaviour": behaviour,
        })
    return valid


def generate_evaluation_suite(project_id: str, agent_id: str, agent_version_id: str) -> dict[str, Any]:
    db = get_supabase_client()
    agent_rows = (db.table("agents").select("id,project_id,name")
                  .eq("id", agent_id).eq("project_id", project_id).limit(1).execute().data or [])
    if not agent_rows:
        raise ValueError("Agent not found in this project.")
    version_rows = (db.table("agent_versions").select("id,agent_id,factory_run_id,version_number,definition")
                    .eq("id", agent_version_id).eq("agent_id", agent_id).limit(1).execute().data or [])
    if not version_rows:
        raise ValueError("Agent version not found.")
    version = version_rows[0]

    docs = db.table("documents").select("id,filename").eq("project_id", project_id).eq("ingestion_status", "completed").execute().data or []
    doc_by_id = {d["id"]: d for d in docs}
    if not doc_by_id:
        raise ValueError("No completed source documents are available.")
    chunk_rows = (db.table("document_chunks").select("id,document_id,chunk_index,content")
                  .in_("document_id", list(doc_by_id)).order("document_id").order("chunk_index").limit(160).execute().data or [])
    chunks = [{**c, "filename": doc_by_id[c["document_id"]]["filename"]}
              for c in chunk_rows if c.get("content")]
    if not chunks:
        raise ValueError("No indexed chunks found. Reprocess the project documents first.")

    prompt_template = PROMPT_PATH.read_text(encoding="utf-8")
    source_payload = [{"id": c["id"], "document": c["filename"],
                       "chunk_index": c["chunk_index"], "content": c["content"]}
                      for c in chunks]
    prompt = (
        prompt_template
        + "\n\nAGENT DEFINITION:\n" + json.dumps(version["definition"], ensure_ascii=False)
        + "\n\nAVAILABLE SOURCE CHUNKS (the only allowed evidence):\n"
        + json.dumps(source_payload, ensure_ascii=False)
    )

    generated = None
    validation_counts = None
    for attempt in range(2):
        attempt_prompt = prompt
        if attempt:
            attempt_prompt += (
                "\n\nRETRY REQUIREMENT: Your previous response did not produce at least 20 valid cases "
                "with source quotations that exactly occur in the supplied chunks. Generate a fresh "
                "set with 12+ answerable, 5+ out_of_scope, and 7+ edge_case cases."
            )
        generated = _parse_json(generate_text(attempt_prompt, temperature=0.15, response_mime_type="application/json"))
        valid = _validate_cases(generated["cases"], chunks)
        counts = {cat: sum(1 for c in valid if c["category"] == cat) for cat in ("answerable", "out_of_scope", "edge_case")}
        validation_counts = counts
        if len(valid) >= MIN_CASES and counts["answerable"] >= 8 and counts["out_of_scope"] >= 4 and counts["edge_case"] >= 5:
            break
    else:
        raise ValueError(f"Gemini generated too few verifiable evaluation cases after retry. Valid cases: {len(valid)}; categories: {validation_counts}. No incomplete suite was saved.")

    run_id = version.get("factory_run_id")
    suite_name = f"{agent_rows[0]['name']} v{version['version_number']} Evaluation Suite"
    suite = db.table("evaluation_suites").insert({
        "project_id": project_id,
        "factory_run_id": run_id,
        "name": suite_name,
        "generation_prompt": prompt_template,
        "total_cases": len(valid),
    }).execute().data[0]

    rows = [{
        "suite_id": suite["id"], "case_number": index,
        "category": case["category"], "question": case["question"],
        "expected_answerable": case["expected_answerable"],
        "expected_facts": case["expected_facts"],
        "expected_sources": case["expected_sources"],
        "expected_behaviour": case["expected_behaviour"],
    } for index, case in enumerate(valid, start=1)]
    inserted = db.table("evaluation_cases").insert(rows).execute().data or []

    artifact = db.table("artifacts").insert({
        "project_id": project_id, "factory_run_id": run_id,
        "agent_version_id": agent_version_id,
        "artifact_type": "evaluation_set",
        "filename": f"{agent_rows[0]['name'].lower().replace(' ', '_')}_v{version['version_number']}_evaluation_set.json",
        "content": {"suite_id": suite["id"], "generation_prompt": prompt_template,
                    "total_cases": len(inserted), "cases": rows},
    }).execute().data

    return {
        "suite_id": suite["id"], "agent_id": agent_id,
        "agent_version_id": agent_version_id, "version_number": version["version_number"],
        "name": suite_name, "total_cases": len(inserted), "category_counts": validation_counts,
        "cases": rows, "artifact_id": artifact[0]["id"] if artifact else None,
        "validation": {"source_quotes_verified": True, "minimum_case_requirement_met": len(inserted) >= MIN_CASES},
    }
