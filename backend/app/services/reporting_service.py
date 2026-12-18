"""Build an honest, consolidated report for a saved ForgeAI agent run."""
from __future__ import annotations
from typing import Any
from app.core.database import get_supabase_client


def _rows(db, table: str, columns: str, **filters) -> list[dict[str, Any]]:
    q = db.table(table).select(columns)
    for key, value in filters.items():
        q = q.eq(key, value)
    return q.execute().data or []


def build_agent_report(project_id: str, owner_id: str, agent_id: str, version_id: str) -> dict[str, Any]:
    db = get_supabase_client()
    project = _rows(db, "projects", "id,name,owner_id", id=project_id, owner_id=owner_id)
    if not project:
        raise ValueError("Project not found or access denied.")
    agents = _rows(db, "agents", "id,project_id,name", id=agent_id, project_id=project_id)
    if not agents:
        raise ValueError("Agent not found in this project.")
    versions = _rows(db, "agent_versions", "id,agent_id,version_number,definition,status,change_summary,created_at", id=version_id, agent_id=agent_id)
    if not versions:
        raise ValueError("Agent version not found.")
    version = versions[0]
    runs = _rows(db, "evaluation_runs", "id,suite_id,agent_version_id,total_cases,passed_cases,failed_cases,groundedness_score,correctness_score,refusal_score,source_accuracy_score,overall_score,created_at", agent_version_id=version_id)
    runs.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    run_reports = []
    for run in runs:
        results = _rows(db, "evaluation_results", "evaluation_case_id,generated_answer,grounded,correct,refusal_correct,source_correct,score,passed,failure_category,judge_reasoning", evaluation_run_id=run["id"])
        case_ids = [r.get("evaluation_case_id") for r in results if r.get("evaluation_case_id")]
        cases = []
        if case_ids:
            cases = db.table("evaluation_cases").select("id,case_number,category,question,expected_answerable,expected_facts,expected_sources,expected_behaviour").in_("id", case_ids).execute().data or []
        case_map = {c["id"]: c for c in cases}
        failures = [{**case_map.get(r.get("evaluation_case_id"), {}), **r} for r in results if not r.get("passed")]
        run_reports.append({**run, "failure_categories": {k: sum(1 for f in failures if (f.get("failure_category") or "other") == k) for k in ("retrieval_miss", "prompt_defect", "hallucination", "wrong_refusal", "other")}, "unresolved_failures": failures})
    iterations = _rows(db, "optimization_iterations", "iteration_number,agent_version_id,evaluation_run_id,failure_categories,changes_made,reason,score_before,score_after,status,created_at", factory_run_id=version.get("factory_run_id")) if version.get("factory_run_id") else []
    iterations.sort(key=lambda x: x.get("iteration_number") or 0)
    latest_run = run_reports[0] if run_reports else None
    return {
        "project": project[0], "agent": agents[0], "agent_version": version,
        "definition": version.get("definition") or {},
        "evaluation_runs": run_reports, "latest_evaluation": latest_run,
        "optimization_iterations": iterations,
        "unresolved_failures": latest_run.get("unresolved_failures", []) if latest_run else [],
        "limitations": (version.get("definition") or {}).get("limitations", []),
        "verdict": "Evaluation not run" if not latest_run else ("All evaluated cases passed; this does not guarantee correctness on unseen questions." if not latest_run.get("failed_cases") else f"{latest_run.get('failed_cases')} of {latest_run.get('total_cases')} evaluated cases failed; see unresolved failures."),
    }
