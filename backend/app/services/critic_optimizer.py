"""Targeted critic-optimizer loop; creates versioned patches and reruns evaluations (max 3)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.core.database import get_supabase_client
from app.core.llm import generate_text
from app.services.evaluation_judge import run_evaluation_judge

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "critic_optimizer_prompt.md"
MAX_ITERATIONS = 3


def _json_object(raw: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not match:
            raise ValueError("Critic-optimizer did not return valid JSON.")
        value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("Critic-optimizer output must be a JSON object.")
    return value


def _get_one(db, table: str, columns: str, **filters):
    query = db.table(table).select(columns)
    for key, value in filters.items():
        query = query.eq(key, value)
    rows = query.limit(1).execute().data or []
    return rows[0] if rows else None


def _failed_cases(db, evaluation_run_id: str) -> list[dict[str, Any]]:
    results = (db.table("evaluation_results")
        .select("evaluation_case_id,generated_answer,retrieved_chunks,failure_category,judge_reasoning,score")
        .eq("evaluation_run_id", evaluation_run_id).eq("passed", False).execute().data or [])
    if not results:
        return []
    ids = [r["evaluation_case_id"] for r in results]
    cases = db.table("evaluation_cases").select(
        "id,case_number,category,question,expected_answerable,expected_facts,expected_sources,expected_behaviour"
    ).in_("id", ids).execute().data or []
    by_id = {c["id"]: c for c in cases}
    merged = []
    for result in results:
        case = by_id.get(result["evaluation_case_id"], {})
        merged.append({**case, **result})
    return merged


def _make_patch(failures: list[dict[str, Any]], definition: dict[str, Any]) -> dict[str, Any]:
    prompt = PROMPT_PATH.read_text(encoding="utf-8")
    payload = {
        "current_definition": {
            "system_prompt": definition.get("system_prompt", ""),
            "retrieval_config": definition.get("retrieval_config", {}),
            "output_contract": definition.get("output_contract", {}),
            "grounding_policy": definition.get("grounding_policy", {}),
        },
        "failed_cases": failures[:30],
    }
    patch = _json_object(generate_text(
        prompt + "\n\nINPUT:\n" + json.dumps(payload, ensure_ascii=False),
        temperature=0.0, response_mime_type="application/json",
    ))
    cfg = definition.get("retrieval_config") or {}
    top_k = patch.get("top_k", cfg.get("top_k", 5))
    threshold = patch.get("similarity_threshold", cfg.get("similarity_threshold", 0.0))
    patch["top_k"] = max(1, min(int(top_k), 10))
    patch["similarity_threshold"] = max(0.0, min(float(threshold), 1.0))
    addendum = patch.get("system_prompt_addendum", "")
    patch["system_prompt_addendum"] = addendum.strip()[:1200] if isinstance(addendum, str) else ""
    return patch


def run_critic_optimizer(
    project_id: str, owner_id: str, agent_id: str, agent_version_id: str,
    suite_id: str, evaluation_run_id: str, max_iterations: int = MAX_ITERATIONS,
) -> dict[str, Any]:
    db = get_supabase_client()
    max_iterations = max(1, min(int(max_iterations), MAX_ITERATIONS))

    # Confirm ownership and that the supplied run belongs to the requested suite/version.
    project = _get_one(db, "projects", "id,owner_id", id=project_id, owner_id=owner_id)
    if not project:
        raise ValueError("Project not found or access denied.")
    agent = _get_one(db, "agents", "id,project_id", id=agent_id, project_id=project_id)
    if not agent:
        raise ValueError("Agent not found in this project.")
    version = _get_one(db, "agent_versions", "id,agent_id,factory_run_id,version_number,definition", id=agent_version_id, agent_id=agent_id)
    if not version:
        raise ValueError("Agent version not found.")
    run = _get_one(db, "evaluation_runs", "id,suite_id,agent_version_id,overall_score,total_cases", id=evaluation_run_id, suite_id=suite_id, agent_version_id=agent_version_id)
    if not run:
        raise ValueError("Evaluation run does not match the selected suite and agent version.")

    current_version = version
    current_run = run
    history = []
    for iteration in range(1, max_iterations + 1):
        before = float(current_run.get("overall_score") or 0)
        failures = _failed_cases(db, current_run["id"])
        if not failures:
            break

        definition = current_version.get("definition") or {}
        patch = _make_patch(failures, definition)
        addendum = patch.get("system_prompt_addendum", "")
        old_cfg = definition.get("retrieval_config") or {}
        new_cfg = {**old_cfg, "top_k": patch["top_k"], "similarity_threshold": patch["similarity_threshold"]}
        changes = []
        new_prompt = definition.get("system_prompt", "")
        if addendum and addendum not in new_prompt:
            new_prompt = new_prompt.rstrip() + "\n\nTARGETED OPTIMIZATION (iteration " + str(iteration) + "):\n" + addendum
            changes.append({"field": "system_prompt", "change": addendum})
        if new_cfg != old_cfg:
            changes.append({"field": "retrieval_config", "before": old_cfg, "after": new_cfg})
        if not changes:
            log = {
                "factory_run_id": current_version.get("factory_run_id"),
                "iteration_number": iteration,
                "agent_version_id": current_version["id"],
                "evaluation_run_id": current_run["id"],
                "failure_categories": sorted({f.get("failure_category") or "other" for f in failures}),
                "changes_made": [], "reason": patch.get("change_reason") or "No safe targeted fix was justified.",
                "score_before": before, "score_after": before, "status": "skipped",
            }
            db.table("optimization_iterations").insert(log).execute()
            history.append(log)
            break

        base_version_number = int(current_version.get("version_number") or 0)
        new_definition = {**definition, "system_prompt": new_prompt, "retrieval_config": new_cfg}
        new_version_row = db.table("agent_versions").insert({
            "agent_id": agent_id,
            "factory_run_id": current_version.get("factory_run_id"),
            "version_number": base_version_number + 1,
            "system_prompt": new_prompt,
            "model_config": definition.get("model_config") or {},
            "retrieval_config": new_cfg,
            "output_contract": definition.get("output_contract") or {},
            "definition": new_definition,
            "change_summary": f"Critic-optimizer iteration {iteration}: {patch.get('change_reason', 'targeted correction')}",
            "status": "draft",
        }).execute().data[0]

        # Preserve the prior version's allowed-tool associations; the optimizer does not
        # silently add or remove capabilities while tuning prompts/retrieval.
        prior_tools = (db.table("agent_version_tools")
            .select("tool_id").eq("agent_version_id", current_version["id"]).execute().data or [])
        if prior_tools:
            db.table("agent_version_tools").insert([
                {"agent_version_id": new_version_row["id"], "tool_id": row["tool_id"]}
                for row in prior_tools
            ]).execute()

        new_eval = run_evaluation_judge(project_id, owner_id, agent_id, new_version_row["id"], suite_id)
        after = float(new_eval.get("scores", {}).get("overall", 0))
        log = {
            "factory_run_id": current_version.get("factory_run_id"),
            "iteration_number": iteration,
            "agent_version_id": new_version_row["id"],
            "evaluation_run_id": new_eval["evaluation_run_id"],
            "failure_categories": sorted({f.get("failure_category") or "other" for f in failures}),
            "changes_made": changes,
            "reason": patch.get("change_reason") or patch.get("diagnosis") or "Targeted optimization based on failed evaluation cases.",
            "score_before": before,
            "score_after": after,
            "status": "completed",
        }
        db.table("optimization_iterations").insert(log).execute()
        history.append(log)
        current_version = {**new_version_row, "version_number": base_version_number + 1, "definition": new_definition}
        current_run = {"id": new_eval["evaluation_run_id"], "overall_score": after, "suite_id": suite_id, "agent_version_id": new_version_row["id"]}
        if after >= 100 or after <= before:
            # Do not burn the remaining budget when the targeted patch did not improve the score.
            break

    return {
        "agent_id": agent_id,
        "starting_agent_version_id": agent_version_id,
        "final_agent_version_id": current_version["id"],
        "final_evaluation_run_id": current_run["id"],
        "starting_score": float(run.get("overall_score") or 0),
        "final_score": float(current_run.get("overall_score") or 0),
        "iterations_used": len(history),
        "max_iterations": max_iterations,
        "iteration_history": history,
        "status": "completed",
    }
