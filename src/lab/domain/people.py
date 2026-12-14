"""Quem é quem na empresa e quem pode ver os dados de quem."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class EmployeeRole(StrEnum):
    """Papel do funcionário no sistema, que define o alcance do acesso."""

    EMPLOYEE = "employee"
    MANAGER = "manager"
    HR = "hr"


@dataclass(frozen=True, slots=True)
class Employee:
    """Funcionário. `manager_id` liga ao gestor direto (vazio para quem não tem)."""

    id: str
    name: str
    department: str
    job_title: str
    role: EmployeeRole
    manager_id: str | None
    hired_on: date


def can_view(actor: Employee, subject: Employee) -> bool:
    """Diz se `actor` pode ver os dados de `subject`.

    RH vê todos; cada um vê a si mesmo; o gestor vê também os subordinados DIRETOS (não a
    cadeia inteira). O papel `MANAGER` é necessário: ter `manager_id` apontando para alguém
    não dá acesso se esse alguém não for gestor.
    """
    if actor.role == EmployeeRole.HR or actor.id == subject.id:
        return True
    return actor.role == EmployeeRole.MANAGER and subject.manager_id == actor.id
