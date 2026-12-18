"""Generate a versioned, declarative agent definition from intake and evidence."""
import json
import re
from typing import Any

from app.core.database import get_supabase_client
from app.core.llm import generate_text


def _json_object(raw: str) -> dict[str, Any]:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise ValueError("Gemini did not return a valid agent definition JSON object.")
        value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("Agent definition must be a JSON object.")
    return value


def generate_project_agent(project_id: str, factory_run_id: str | None = None) -> dict[str, Any]:
    db = get_supabase_client()
    project_result = db.table("projects").select("id,name,description,original_brief").eq("id", project_id).limit(1).execute()
    if not project_result.data:
        raise ValueError("Project not found.")
    project = project_result.data[0]

    req_result = (db.table("requirements")
        .select("id,version,scope,audience,tone,must_answer,must_refuse,groundability_report,clarifying_answers")
        .eq("project_id", project_id).order("version", desc=True).limit(1).execute())
    if not req_result.data:
        raise ValueError("Complete the requirements interview before generating an agent.")
    req = req_result.data[0]
    full_report = req.get("groundability_report") or {}
    ground = full_report.get("document_groundability") if isinstance(full_report, dict) else None
    if not ground:
        raise ValueError("Run the document-groundability review before generating an agent.")

    docs_result = (db.table("documents").select("id,filename,ingestion_status")
        .eq("project_id", project_id).eq("ingestion_status", "completed").execute())
    docs = docs_result.data or []
    if not docs:
        raise ValueError("At least one successfully processed source document is required.")

    tool_result = db.table("tool_registry").select("id,name,description,input_schema,output_schema").eq("enabled", True).execute()
    tools = tool_result.data or []
    safe_tools = [{k: t.get(k) for k in ("name", "description", "input_schema", "output_schema")} for t in tools]

    requirement_payload = {
        "version": req.get("version"), "scope": req.get("scope") or [],
        "audience": req.get("audience"), "tone": req.get("tone"),
        "must_answer": req.get("must_answer") or [], "must_refuse": req.get("must_refuse") or [],
        "clarifying_answers": req.get("clarifying_answers") or [],
        "intake_metadata": {k: full_report.get(k) for k in ("agent_purpose", "output_format", "assumptions", "open_gaps")},
    }
    prompt = f"""
You are ForgeAI's agent-definition compiler. Create a practical declarative configuration
for a generic RAG agent. Do not generate Python code. Use only the project brief,
requirements, groundability report, and enabled tool registry below.

Return ONLY JSON with this exact top-level shape:
{{
 "name":"short agent name",
 "description":"one sentence",
 "purpose":"clear purpose",
 "system_prompt":"complete executable system instruction for the runtime",
 "model_config":{{"provider":"gemini","temperature":0.2}},
 "retrieval_config":{{"strategy":"semantic_similarity","top_k":5,"similarity_threshold":0.25,"chunking":{{"strategy":"existing_indexed_chunks","chunk_size":800,"chunk_overlap":120}},"citation_required":true}},
 "tools":["tool_name"],
 "output_contract":{{"format":"markdown","required_fields":[],"citation_format":"[source: filename, chunk: index]"}},
 "grounding_policy":{{"answer_when":"...","abstain_when":"...","escalation":"..."}},
 "known_limitations":["..."],
 "unsupported_claims_to_avoid":["..."]
}}

Rules:
- Choose tools only from the enabled registry. Use no tool unless useful.
- The agent must answer only from retrieved project evidence for policy/factual claims,
  cite source filename and chunk index, distinguish evidence from inference, and abstain
  when evidence is missing, contradictory, or insufficient.
- Include all groundability recommended constraints and unsupported claims to avoid.
- A user requirement is not proof of a working capability. In particular, never claim
  authentication, JWT verification, RBAC, or database enforcement is implemented based
  only on requirements. These are currently unsupported unless evidence says otherwise.
- Do not invent contact details, policies, entitlements, URLs, or procedures.
- Never imply that absent information is a negative fact; say it is not documented.
- system_prompt must be self-contained and runtime-ready, not a description of a prompt.

PROJECT:
{json.dumps(project, ensure_ascii=False)}

REQUIREMENTS:
{json.dumps(requirement_payload, ensure_ascii=False)}

GROUNDABILITY REPORT:
{json.dumps(ground, ensure_ascii=False)}

AVAILABLE TOOLS:
{json.dumps(safe_tools, ensure_ascii=False)}
"""
    definition = _json_object(generate_text(prompt, temperature=0.15, response_mime_type="application/json"))

    required_strings = ("name", "description", "purpose", "system_prompt")
    if any(not isinstance(definition.get(k), str) or not definition[k].strip() for k in required_strings):
        raise ValueError("Generated agent definition is missing required text fields.")
    for key in ("model_config", "retrieval_config", "output_contract", "grounding_policy"):
        if not isinstance(definition.get(key), dict):
            raise ValueError(f"Generated agent definition has an invalid {key} object.")

    # Enforce non-negotiable constraints outside the model's discretion.
    definition["retrieval_config"].update({"strategy": "semantic_similarity", "citation_required": True})
    definition["grounding_policy"]["abstain_when"] = (
        (definition["grounding_policy"].get("abstain_when", "" ) +
         " Abstain whenever indexed evidence does not directly support the answer; state that the information is not documented. "
         "Never claim application authentication, JWT verification, RBAC, or database role enforcement is implemented without implementation evidence.").strip()
    )
    definition["tools"] = list(dict.fromkeys(
        name for name in (definition.get("tools") or [])
        if isinstance(name, str) and any(t["name"] == name for t in tools)
    ))
    definition["known_limitations"] = list(dict.fromkeys(
        (definition.get("known_limitations") if isinstance(definition.get("known_limitations"), list) else [])
        + [f"{item.get('requirement')}: {item.get('gap')}" for item in ground.get("requirements", [])
           if isinstance(item, dict) and item.get("status") in ("unsupported", "partially_supported") and item.get("gap")]
    ))
    definition["unsupported_claims_to_avoid"] = list(dict.fromkeys(
        (definition.get("unsupported_claims_to_avoid") if isinstance(definition.get("unsupported_claims_to_avoid"), list) else [])
        + (ground.get("unsupported_claims_to_avoid") if isinstance(ground.get("unsupported_claims_to_avoid"), list) else [])
    ))
    definition["definition_version"] = "1.0"
    definition["requirements_version"] = req.get("version")
    definition["groundability_status"] = ground.get("overall_status", "needs_attention")
    definition["source_documents"] = [d["filename"] for d in docs]

    # A generation always creates a new draft version; it never silently activates it.
    run_id = factory_run_id
    if not run_id:
        run = db.table("factory_runs").insert({
            "project_id": project_id, "status": "completed", "current_stage": "agent_generation",
            "metadata": {"stage": "agent_generation", "requirements_version": req.get("version")},
        }).execute()
        run_id = run.data[0]["id"]

    agent_result = (db.table("agents").select("id,name").eq("project_id", project_id)
                    .eq("name", definition["name"]).limit(1).execute())
    if agent_result.data:
        agent_id = agent_result.data[0]["id"]
    else:
        created = db.table("agents").insert({
            "project_id": project_id, "name": definition["name"],
            "description": definition["description"], "status": "draft",
        }).execute()
        agent_id = created.data[0]["id"]

    versions = (db.table("agent_versions").select("version_number").eq("agent_id", agent_id)
                .order("version_number", desc=True).limit(1).execute())
    version_number = int(versions.data[0]["version_number"]) + 1 if versions.data else 1
    version_row = db.table("agent_versions").insert({
        "agent_id": agent_id, "factory_run_id": run_id, "version_number": version_number,
        "system_prompt": definition["system_prompt"], "model_config": definition["model_config"],
        "retrieval_config": definition["retrieval_config"], "output_contract": definition["output_contract"],
        "definition": definition, "change_summary": "Initial agent definition generated from intake and document-groundability evidence.",
        "status": "draft",
    }).execute().data[0]

    for tool_name in definition["tools"]:
        tool = next(t for t in tools if t["name"] == tool_name)
        db.table("agent_version_tools").insert({"agent_version_id": version_row["id"], "tool_id": tool["id"]}).execute()

    artifact = db.table("artifacts").insert({
        "project_id": project_id, "factory_run_id": run_id, "agent_version_id": version_row["id"],
        "artifact_type": "agent_definition", "filename": f"{definition['name'].lower().replace(' ', '_')}_v{version_number}.json",
        "content": definition,
    }).execute()

    return {"agent_id": agent_id, "agent_version_id": version_row["id"],
            "version_number": version_number, "status": "draft", "definition": definition,
            "artifact_id": artifact.data[0]["id"] if artifact.data else None}
