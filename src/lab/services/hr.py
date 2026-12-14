"""Caso de uso de RH: identifica quem pergunta, confere o acesso e monta o contexto da Lana.

A autorização é feita AQUI, em código, antes de qualquer dado chegar ao prompt. Pedir à Lana
"só responda sobre o funcionário certo" não protege nada: prompt não é controle de acesso.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from lab.domain.hour_bank import HourBank, WorkDay, compute_hour_bank
from lab.domain.people import Employee, can_view
from lab.domain.vacation import VacationPeriod
from lab.repositories.employees import EmployeeRepository

PERIOD_DAYS = 30
RECENT_ENTRIES = 5
WEEKDAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


class UnauthenticatedError(Exception):
    """Faltou identificar o usuário, ou o id informado não existe."""


class ForbiddenError(Exception):
    """O usuário existe, mas não pode ver os dados do funcionário pedido."""


class EmployeeNotFoundError(Exception):
    """Não existe funcionário com esse id."""


@dataclass(frozen=True, slots=True)
class EmployeeSummary:
    """Tudo o que se sabe de um funcionário em um período, já calculado."""

    employee: Employee
    manager_name: str | None
    schedule: list[WorkDay]
    period_start: date
    period_end: date
    hour_bank: HourBank
    vacations: list[VacationPeriod]


def format_minutes(minutes: int) -> str:
    """Formata minutos como `+1h20`, `-0h45` ou `0h00`, com sinal explícito."""
    sign = "+" if minutes > 0 else "-" if minutes < 0 else ""
    hours, rest = divmod(abs(minutes), 60)
    return f"{sign}{hours}h{rest:02d}"


class HrService:
    """Operações de RH sobre o repositório, sempre com checagem de acesso."""

    def __init__(self, repository: EmployeeRepository) -> None:
        """Recebe o repositório da requisição."""
        self._repository = repository

    def authenticate(self, user_id: str | None) -> Employee:
        """Resolve o usuário atual. Hoje basta o id (demo); a fase 7 troca por JWT."""
        user = self._repository.get(user_id) if user_id else None
        if user is None:
            raise UnauthenticatedError
        return user

    def subject_for(self, actor: Employee, employee_id: str | None) -> Employee:
        """Devolve de quem são os dados pedidos (o próprio usuário se não informado).

        404 se o funcionário não existe; 403 se existe mas `actor` não pode vê-lo.
        """
        if employee_id is None or employee_id == actor.id:
            return actor
        subject = self._repository.get(employee_id)
        if subject is None:
            raise EmployeeNotFoundError(employee_id)
        if not can_view(actor, subject):
            raise ForbiddenError(employee_id)
        return subject

    def visible_to(self, actor: Employee) -> list[Employee]:
        """Funcionários cujos dados `actor` pode ver (mesma regra de `can_view`)."""
        return [e for e in self._repository.list_all() if can_view(actor, e)]

    def demo_users(self) -> list[Employee]:
        """Todos os funcionários, para o seletor de "quem sou eu" do modo demo."""
        return self._repository.list_all()

    def summary(self, subject: Employee, today: date) -> EmployeeSummary:
        """Calcula jornada, banco de horas dos últimos 30 dias (sem hoje) e férias."""
        period_end = today - timedelta(days=1)
        period_start = period_end - timedelta(days=PERIOD_DAYS - 1)
        schedule = self._repository.schedule(subject.id)
        entries = self._repository.time_entries(subject.id, period_start, period_end)
        manager = self._repository.get(subject.manager_id) if subject.manager_id else None
        return EmployeeSummary(
            employee=subject,
            manager_name=manager.name if manager else None,
            schedule=schedule,
            period_start=period_start,
            period_end=period_end,
            hour_bank=compute_hour_bank(schedule, entries, period_start, period_end),
            vacations=self._repository.vacations(subject.id),
        )

    def grounding(self, actor: Employee, subject: Employee, today: date) -> str:
        """Texto com os dados do funcionário, para o prompt da Lana (grounding)."""
        s = self.summary(subject, today)
        e = s.employee
        bank = s.hour_bank
        lines = [
            f"Quem está perguntando: {actor.name} (papel: {actor.role.value}).",
            f"Funcionário consultado: {e.name}, {e.job_title}, departamento {e.department}, "
            f"admitido em {e.hired_on.isoformat()}, gestor: {s.manager_name or 'nenhum'}.",
            f"Jornada: {self._schedule_text(s.schedule)}.",
            f"Banco de horas de {s.period_start.isoformat()} a {s.period_end.isoformat()}: "
            f"trabalhadas {format_minutes(bank.worked_minutes).lstrip('+')}, "
            f"esperadas {format_minutes(bank.expected_minutes).lstrip('+')}, "
            f"saldo {format_minutes(bank.balance_minutes)}.",
            f"Faltas no período: {self._dates_text(bank.absences)}.",
            f"Dias com marcação incompleta (fora do saldo): "
            f"{self._dates_text(bank.incomplete_days)}.",
            "Férias: " + self._vacations_text(s.vacations),
        ]
        return "\n".join(lines)

    @staticmethod
    def _schedule_text(schedule: list[WorkDay]) -> str:
        """Resume a jornada, ex.: `seg-sex 09:00-18:00 (intervalo 60 min)`."""
        if not schedule:
            return "não cadastrada"
        first = schedule[0]
        days = f"{WEEKDAYS[schedule[0].weekday]}-{WEEKDAYS[schedule[-1].weekday]}"
        return (
            f"{days} {first.start.strftime('%H:%M')}-{first.end.strftime('%H:%M')} "
            f"(intervalo {first.break_minutes} min)"
        )

    @staticmethod
    def _dates_text(days: list[date]) -> str:
        """Lista de datas legível, ou `nenhuma`."""
        return ", ".join(d.strftime("%d/%m/%Y") for d in days) if days else "nenhuma"

    @staticmethod
    def _vacations_text(vacations: list[VacationPeriod]) -> str:
        """Um item por período aquisitivo, com o saldo de dias."""
        if not vacations:
            return "nenhum período registrado."
        return "; ".join(
            f"período {v.accrual_start.strftime('%d/%m/%Y')} a "
            f"{v.accrual_end.strftime('%d/%m/%Y')}: direito {v.days_entitled} dias, "
            f"gozados {v.days_taken}, saldo {v.days_left}"
            for v in vacations
        )
