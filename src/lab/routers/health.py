"""Rota de saúde do serviço."""

from fastapi import APIRouter

from lab.deps import LLMDep
from lab.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Estado do serviço",
    description="Confirma que a API está de pé e informa o modelo configurado.",
)
def get_health(llm: LLMDep) -> HealthResponse:
    """Responde `ok` junto com o modelo em uso."""
    return HealthResponse(status="ok", model=llm.model)
