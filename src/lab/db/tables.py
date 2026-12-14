"""Tabelas do SQLAlchemy. São detalhe de persistência: o resto do código usa o `domain`."""

from datetime import date, time

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarativa das tabelas."""


class EmployeeRow(Base):
    """Funcionário; `manager_id` aponta para outro funcionário."""

    __tablename__ = "employees"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    department: Mapped[str] = mapped_column(String(60))
    job_title: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(16))
    manager_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), default=None)
    hired_on: Mapped[date]


class WorkScheduleRow(Base):
    """Jornada contratada: uma linha por dia da semana trabalhado."""

    __tablename__ = "work_schedules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    weekday: Mapped[int]
    start: Mapped[time]
    end: Mapped[time]
    break_minutes: Mapped[int]


class TimeEntryRow(Base):
    """Marcação de ponto de um dia."""

    __tablename__ = "time_entries"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    day: Mapped[date] = mapped_column(index=True)
    clock_in: Mapped[time]
    clock_out: Mapped[time | None] = mapped_column(default=None)


class VacationRow(Base):
    """Período aquisitivo de férias."""

    __tablename__ = "vacation_periods"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    accrual_start: Mapped[date]
    accrual_end: Mapped[date]
    days_entitled: Mapped[int]
    days_taken: Mapped[int]
