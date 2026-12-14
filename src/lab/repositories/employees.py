"""Consultas de funcionários, jornada, marcações e férias."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from lab.db.tables import EmployeeRow, TimeEntryRow, VacationRow, WorkScheduleRow
from lab.domain.hour_bank import TimeEntry, WorkDay
from lab.domain.people import Employee, EmployeeRole
from lab.domain.vacation import VacationPeriod


class EmployeeRepository:
    """Lê os dados de RH. Só leitura; a escrita fica no seed."""

    def __init__(self, session: Session) -> None:
        """Recebe a sessão da requisição."""
        self._session = session

    def get(self, employee_id: str) -> Employee | None:
        """Busca um funcionário pelo id, ou None."""
        row = self._session.get(EmployeeRow, employee_id)
        return self._to_employee(row) if row else None

    def list_all(self) -> list[Employee]:
        """Todos os funcionários, em ordem alfabética."""
        rows = self._session.scalars(select(EmployeeRow).order_by(EmployeeRow.name))
        return [self._to_employee(row) for row in rows]

    def schedule(self, employee_id: str) -> list[WorkDay]:
        """Jornada contratada, de segunda a domingo."""
        rows = self._session.scalars(
            select(WorkScheduleRow)
            .where(WorkScheduleRow.employee_id == employee_id)
            .order_by(WorkScheduleRow.weekday)
        )
        return [WorkDay(r.weekday, r.start, r.end, r.break_minutes) for r in rows]

    def time_entries(self, employee_id: str, start: date, end: date) -> list[TimeEntry]:
        """Marcações entre `start` e `end` (inclusive), da mais antiga para a mais nova."""
        rows = self._session.scalars(
            select(TimeEntryRow)
            .where(
                TimeEntryRow.employee_id == employee_id,
                TimeEntryRow.day >= start,
                TimeEntryRow.day <= end,
            )
            .order_by(TimeEntryRow.day)
        )
        return [TimeEntry(r.day, r.clock_in, r.clock_out) for r in rows]

    def vacations(self, employee_id: str) -> list[VacationPeriod]:
        """Períodos aquisitivos, do mais antigo para o mais novo."""
        rows = self._session.scalars(
            select(VacationRow)
            .where(VacationRow.employee_id == employee_id)
            .order_by(VacationRow.accrual_start)
        )
        return [
            VacationPeriod(r.accrual_start, r.accrual_end, r.days_entitled, r.days_taken)
            for r in rows
        ]

    def is_empty(self) -> bool:
        """Diz se ainda não há nenhum funcionário (banco recém-criado)."""
        return self._session.scalar(select(EmployeeRow.id).limit(1)) is None

    @staticmethod
    def _to_employee(row: EmployeeRow) -> Employee:
        """Converte a linha do banco no objeto de domínio."""
        return Employee(
            id=row.id,
            name=row.name,
            department=row.department,
            job_title=row.job_title,
            role=EmployeeRole(row.role),
            manager_id=row.manager_id,
            hired_on=row.hired_on,
        )
