from fastapi import APIRouter

from app.models.schemas import HealthResponse
from app.config import settings

router = APIRouter(tags=["健康检查"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(
        status="healthy",
        version=settings.APP_VERSION,
        components={
            "llm": "not_initialized",
            "embedding": "not_initialized",
            "vectorstore": "not_initialized",
            "reranker": "not_initialized"
        }
    )


@router.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs"
    }
