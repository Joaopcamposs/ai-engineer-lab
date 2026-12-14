"""Rotas da fase 4: funcionários de RH, sempre filtrados pelo acesso do usuário."""

from datetime import date
from typing import Any

from fastapi import APIRouter

from lab.deps import CurrentUserDep, HrDep
from lab.schemas import (
    DemoUserOut,
    EmployeeDetail,
    EmployeeOut,
    ErrorResponse,
    HourBankOut,
    VacationOut,
)

router = APIRouter(prefix="/v1", tags=["rh"])

ERROR_BODY: dict[str, Any] = {"model": ErrorResponse}


@router.get(
    "/demo-users",
    response_model=list[DemoUserOut],
    summary="Usuários do login simulado",
    description=(
        "Pública e só para a demo: alimenta o seletor "
        '"Você é". Some na fase 7, quando entra o login com JWT.'
    ),
)
def get_demo_users(hr: HrDep) -> list[DemoUserOut]:
    """Lista todos os funcionários como possíveis usuários."""
    return [DemoUserOut.model_validate(e) for e in hr.demo_users()]


@router.get(
    "/me",
    response_model=EmployeeOut,
    responses={401: ERROR_BODY},
    summary="Usuário atual",
    description="Devolve o funcionário identificado por `X-User-Id`.",
)
def get_me(user: CurrentUserDep) -> EmployeeOut:
    """Quem sou eu."""
    return EmployeeOut.model_validate(user)


@router.get(
    "/employees",
    response_model=list[EmployeeOut],
    responses={401: ERROR_BODY},
    summary="Funcionários visíveis",
    description=(
        "RH vê todos; gestor vê a si e aos seus liderados diretos; funcionário vê só a si."
    ),
)
def list_employees(user: CurrentUserDep, hr: HrDep) -> list[EmployeeOut]:
    """Lista só quem o usuário pode consultar."""
    return [EmployeeOut.model_validate(e) for e in hr.visible_to(user)]


@router.get(
    "/employees/{employee_id}",
    response_model=EmployeeDetail,
    responses={401: ERROR_BODY, 403: ERROR_BODY, 404: ERROR_BODY},
    summary="Detalhe de um funcionário",
    description=(
        "Cadastro, banco de horas dos últimos 30 dias e férias. "
        "403 se o funcionário existe mas o usuário não tem acesso."
    ),
)
def get_employee(employee_id: str, user: CurrentUserDep, hr: HrDep) -> EmployeeDetail:
    """Resumo de RH de um funcionário, após checar o acesso."""
    summary = hr.summary(hr.subject_for(user, employee_id), date.today())
    bank = summary.hour_bank
    return EmployeeDetail(
        employee=EmployeeOut.model_validate(summary.employee),
        manager_name=summary.manager_name,
        hour_bank=HourBankOut(
            period_start=summary.period_start,
            period_end=summary.period_end,
            worked_minutes=bank.worked_minutes,
            expected_minutes=bank.expected_minutes,
            balance_minutes=bank.balance_minutes,
            absences=bank.absences,
            incomplete_days=bank.incomplete_days,
        ),
        vacations=[VacationOut.model_validate(v) for v in summary.vacations],
    )
