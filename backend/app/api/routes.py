from fastapi import APIRouter
from app.api.auth import router as auth_router
from app.api.projects import router as projects_router
from app.api.documents import router as documents_router
from app.api.retrieval import router as retrieval_router
from app.api.intake import router as intake_router
from app.api.agents import router as agents_router
from app.api.evaluations import router as evaluations_router
from app.api.agent_chat import router as agent_chat_router
from app.schemas.health import HealthResponse

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(projects_router)
api_router.include_router(documents_router)
api_router.include_router(retrieval_router)
api_router.include_router(intake_router)
api_router.include_router(agents_router)
api_router.include_router(evaluations_router)
api_router.include_router(agent_chat_router)


@api_router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    return HealthResponse(status="ok", service="forgeai-backend", version="0.3.0")
