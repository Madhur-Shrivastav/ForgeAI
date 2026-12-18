from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_current_user, require_project_owner
from app.core.database import get_supabase_client
from app.schemas.intake import (
    IntakeAnswer,
    IntakeAnswerResponse,
    IntakeStartResponse,
)
from app.services.intake_service import advance_intake, MAX_INTAKE_QUESTIONS

router = APIRouter(
    prefix="/projects/{project_id}/intake",
    tags=["Agent Intake"],
)


def _get_intake_run(project_id: str, run_id: str, user_id: str) -> dict:
    require_project_owner(project_id, user_id)

    result = (
        get_supabase_client()
        .table("factory_runs")
        .select("id,project_id,status,current_stage,metadata")
        .eq("id", run_id)
        .eq("project_id", project_id)
        .limit(1)
        .execute()
    )

    if not result.data:
        raise HTTPException(status_code=404, detail="Intake run not found.")

    return result.data[0]


def _save_requirements(
    project_id: str,
    run_id: str,
    requirements: dict,
    answers: list[dict] | None = None,
) -> None:
    client = get_supabase_client()

    latest_result = (
        client.table("requirements")
        .select("version")
        .eq("project_id", project_id)
        .order("version", desc=True)
        .limit(1)
        .execute()
    )

    latest = latest_result.data or []
    version = int(latest[0]["version"]) + 1 if latest else 1

    client.table("requirements").insert(
        {
            "project_id": project_id,
            "factory_run_id": run_id,
            "version": version,
            "scope": requirements.get("scope", []),
            "audience": requirements.get("audience"),
            "tone": requirements.get("tone"),
            "must_answer": requirements.get("must_answer", []),
            "must_refuse": requirements.get("must_refuse", []),
            "groundability_report": {
                "agent_purpose": requirements.get("agent_purpose"),
                "output_format": requirements.get("output_format"),
                "assumptions": requirements.get("assumptions", []),
                "open_gaps": requirements.get("open_gaps", []),
            },
            "clarifying_answers": answers or [],
        }
    ).execute()


@router.post(
    "/start",
    response_model=IntakeStartResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_intake(user: dict = Depends(get_current_user), project_id: str = ""):
    project = require_project_owner(project_id, user["id"])
    brief = (project.get("original_brief") or "").strip()

    if not brief:
        raise HTTPException(
            status_code=400,
            detail="Project brief is empty. Add a brief before starting intake.",
        )

    client = get_supabase_client()
    now = datetime.now(timezone.utc).isoformat()

    run_result = (
        client.table("factory_runs")
        .insert(
            {
                "project_id": project_id,
                "status": "running",
                "current_stage": "intake",
                "started_at": now,
                "metadata": {
                    "intake": {
                        "questions": [],
                        "answers": [],
                        "status": "in_progress",
                    }
                },
            }
        )
        .execute()
    )

    if not run_result.data:
        raise HTTPException(status_code=500, detail="Could not create intake run.")

    run = run_result.data[0]

    try:
        step = advance_intake(brief, [], [])
        questions = [step["question"]] if step["question"] else []
        complete = step["complete"]

        intake_state = {
            "questions": questions,
            "answers": [],
            "status": "completed" if complete else "in_progress",
            "requirements": step["requirements"] if complete else None,
        }

        update_data = {
            "status": "completed" if complete else "running",
            "current_stage": "intake_complete" if complete else "intake",
            "metadata": {"intake": intake_state},
        }
        if complete:
            update_data["completed_at"] = datetime.now(timezone.utc).isoformat()

        client.table("factory_runs").update(update_data).eq("id", run["id"]).execute()

        if complete:
            _save_requirements(project_id, run["id"], step["requirements"])

        return IntakeStartResponse(
            factory_run_id=str(run["id"]),
            status=intake_state["status"],
            questions_asked=len(questions),
            max_questions=MAX_INTAKE_QUESTIONS,
            next_question=step["question"],
            message=(
                "Intake requirements captured."
                if complete
                else "Please answer the clarification question."
            ),
        )

    except Exception as exc:
        client.table("factory_runs").update(
            {
                "status": "failed",
                "current_stage": "intake",
                "error_message": str(exc)[:1000],
            }
        ).eq("id", run["id"]).execute()

        raise HTTPException(
            status_code=502,
            detail=f"Intake generation failed: {exc}",
        ) from exc


@router.post(
    "/{run_id}/answer",
    response_model=IntakeAnswerResponse,
)
def answer_intake(
    project_id: str,
    run_id: str,
    payload: IntakeAnswer,
    user: dict = Depends(get_current_user),
):
    run = _get_intake_run(project_id, run_id, user["id"])
    metadata = run.get("metadata") or {}
    intake = metadata.get("intake") or {}

    if intake.get("status") != "in_progress":
        raise HTTPException(
            status_code=409,
            detail="This intake interview is already complete.",
        )

    questions = intake.get("questions") or []
    answers = intake.get("answers") or []

    if not questions or len(questions) != len(answers) + 1:
        raise HTTPException(
            status_code=409,
            detail="Intake state is inconsistent.",
        )

    answers.append(
        {
            "question": questions[-1],
            "answer": payload.answer.strip(),
        }
    )

    project = require_project_owner(project_id, user["id"])
    brief = (project.get("original_brief") or "").strip()

    try:
        step = advance_intake(brief, questions, answers)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not process intake answer: {exc}",
        ) from exc

    if step["question"] and len(questions) < MAX_INTAKE_QUESTIONS:
        questions.append(step["question"])

    complete = step["complete"] or len(questions) >= MAX_INTAKE_QUESTIONS

    intake_state = {
        "questions": questions,
        "answers": answers,
        "status": "completed" if complete else "in_progress",
        "requirements": step["requirements"] if complete else None,
    }

    update_data = {
        "status": "completed" if complete else "running",
        "current_stage": "intake_complete" if complete else "intake",
        "metadata": {"intake": intake_state},
    }
    if complete:
        update_data["completed_at"] = datetime.now(timezone.utc).isoformat()

    client = get_supabase_client()
    (
        client.table("factory_runs")
        .update(update_data)
        .eq("id", run_id)
        .eq("project_id", project_id)
        .execute()
    )

    if complete:
        _save_requirements(project_id, run_id, step["requirements"], answers)

    return IntakeAnswerResponse(
        factory_run_id=run_id,
        status=intake_state["status"],
        questions_asked=len(questions),
        max_questions=MAX_INTAKE_QUESTIONS,
        next_question=None if complete else step["question"],
        requirements=step["requirements"] if complete else None,
        message=(
            "Interview complete. Requirements have been saved."
            if complete
            else "Answer recorded. Please answer the next question."
        ),
    )



@router.get("/latest")
def get_latest_intake(project_id: str, user: dict = Depends(get_current_user)):
    """Restore the latest intake interview and captured requirements after reload."""
    require_project_owner(project_id, user["id"])
    db = get_supabase_client()
    runs = (
        db.table("factory_runs")
        .select("id,project_id,status,current_stage,metadata,started_at,completed_at")
        .eq("project_id", project_id)
        .order("started_at", desc=True)
        .limit(1)
        .execute()
        .data or []
    )
    if not runs:
        return {"factory_run_id": None, "status": "not_started", "questions": [],
                "answers": [], "next_question": None, "requirements": None,
                "groundability_report": None}
    run = runs[0]
    intake = (run.get("metadata") or {}).get("intake") or {}
    requirement_rows = (
        db.table("requirements")
        .select("id,version,scope,audience,tone,must_answer,must_refuse,groundability_report,clarifying_answers")
        .eq("project_id", project_id)
        .order("version", desc=True)
        .limit(1)
        .execute()
        .data or []
    )
    requirement = requirement_rows[0] if requirement_rows else None
    captured = None
    if requirement:
        captured = {
            "scope": requirement.get("scope") or [],
            "audience": requirement.get("audience"),
            "tone": requirement.get("tone"),
            "must_answer": requirement.get("must_answer") or [],
            "must_refuse": requirement.get("must_refuse") or [],
            "clarifying_answers": requirement.get("clarifying_answers") or [],
            **(requirement.get("groundability_report") or {}),
        }
    saved_ground = (requirement or {}).get("groundability_report") or {}
    return {
        "factory_run_id": run["id"],
        "status": intake.get("status") or ("completed" if requirement else run.get("status", "in_progress")),
        "questions": intake.get("questions") or [],
        "answers": intake.get("answers") or [],
        "next_question": (intake.get("questions") or [None])[-1] if intake.get("status") == "in_progress" else None,
        "requirements": intake.get("requirements") or captured,
        "groundability_report": saved_ground.get("document_groundability"),
        "requirements_version": requirement.get("version") if requirement else None,
    }


@router.get("/groundability")
def get_saved_groundability(project_id: str, user: dict = Depends(get_current_user)):
    """Return the previously persisted groundability report without rerunning Gemini."""
    require_project_owner(project_id, user["id"])
    rows = (
        get_supabase_client().table("requirements")
        .select("id,version,groundability_report")
        .eq("project_id", project_id)
        .order("version", desc=True)
        .limit(1)
        .execute()
        .data or []
    )
    if not rows:
        return {"report": None}
    report = (rows[0].get("groundability_report") or {}).get("document_groundability")
    return {"report": report, "requirements_version": rows[0].get("version")}


@router.post("/groundability/review")
def run_groundability_review(
    project_id: str,
    user: dict = Depends(get_current_user),
):
    require_project_owner(project_id, user["id"])

    from app.services.groundability_service import review_project_groundability

    try:
        return review_project_groundability(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Document-groundability review failed: {str(exc)[:500]}",
        ) from exc
