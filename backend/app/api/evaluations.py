from fastapi import APIRouter, Depends, HTTPException
from app.core.database import get_supabase_client
from app.api.dependencies import get_current_user, require_project_owner
from app.services.evaluation_generator import generate_evaluation_suite
from app.services.evaluation_judge import run_evaluation_judge

router = APIRouter(prefix="/projects/{project_id}/agents/{agent_id}/versions/{agent_version_id}/evaluations", tags=["Evaluations"])


@router.get("/history")
def get_evaluation_history(
    project_id: str,
    agent_id: str,
    agent_version_id: str,
    user: dict = Depends(get_current_user),
):
    """Restore evaluation suites, cases, runs and per-case results for a version."""
    require_project_owner(project_id, user["id"])
    db = get_supabase_client()
    agent = (db.table("agents").select("id,project_id")
             .eq("id", agent_id).eq("project_id", project_id).limit(1).execute().data or [])
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found in this project.")
    version = (db.table("agent_versions").select("id,agent_id")
               .eq("id", agent_version_id).eq("agent_id", agent_id).limit(1).execute().data or [])
    if not version:
        raise HTTPException(status_code=404, detail="Agent version not found.")
    suites = (db.table("evaluation_suites").select("*")
              .eq("project_id", project_id).order("created_at", desc=True).execute().data or [])
    output_suites = []
    for suite in suites:
        cases = (db.table("evaluation_cases").select("*")
                 .eq("suite_id", suite["id"]).order("case_number").execute().data or [])
        output_suites.append({**suite, "cases": cases})
    runs = (db.table("evaluation_runs").select("*")
            .eq("agent_version_id", agent_version_id)
            .order("created_at", desc=True).execute().data or [])
    output_runs = []
    for run in runs:
        results = (db.table("evaluation_results").select("*")
                   .eq("evaluation_run_id", run["id"]).execute().data or [])
        output_runs.append({**run, "results": results})
    return {"suites": output_suites, "evaluation_runs": output_runs}


@router.post("/generate")
def generate_evaluations(
    project_id: str,
    agent_id: str,
    agent_version_id: str,
    user: dict = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    try:
        return generate_evaluation_suite(project_id, agent_id, agent_version_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Evaluation generation failed: {str(exc)[:500]}") from exc


@router.post("/suites/{suite_id}/run")
def run_evaluation(
    project_id: str,
    agent_id: str,
    agent_version_id: str,
    suite_id: str,
    user: dict = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    try:
        return run_evaluation_judge(project_id, user["id"], agent_id, agent_version_id, suite_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Evaluation run failed: {str(exc)[:500]}") from exc


@router.post("/suites/{suite_id}/optimize")
def optimize_agent(
    project_id: str,
    agent_id: str,
    agent_version_id: str,
    suite_id: str,
    evaluation_run_id: str,
    max_iterations: int = 3,
    user: dict = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    from app.services.critic_optimizer import run_critic_optimizer
    try:
        return run_critic_optimizer(
            project_id=project_id,
            owner_id=user["id"],
            agent_id=agent_id,
            agent_version_id=agent_version_id,
            suite_id=suite_id,
            evaluation_run_id=evaluation_run_id,
            max_iterations=max_iterations,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Optimization failed: {str(exc)[:500]}") from exc


@router.get("/report")
def get_agent_report(
    project_id: str,
    agent_id: str,
    agent_version_id: str,
    user: dict = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])
    from app.services.reporting_service import build_agent_report
    try:
        return build_agent_report(project_id, user["id"], agent_id, agent_version_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Report generation failed: {str(exc)[:500]}") from exc
