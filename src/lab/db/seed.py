"""Dados de demonstração, 100% fictícios, gerados de forma determinística.

Cada pessoa tem um "perfil" que provoca um caso interessante (saldo alto, atrasos, falta,
marcação incompleta...), para dar o que perguntar à Lana e o que testar.
"""

import random
from dataclasses import dataclass, field
from datetime import date, time, timedelta

from sqlalchemy.orm import Session

from lab.db.tables import EmployeeRow, TimeEntryRow, VacationRow, WorkScheduleRow
from lab.domain.people import EmployeeRole

HISTORY_DAYS = 90


@dataclass(frozen=True, slots=True)
class Profile:
    """Comportamento de ponto de uma pessoa, em minutos e em dias atrás (a partir de hoje)."""

    late_minutes: int = 0
    extra_minutes: int = 0
    absent_days_ago: list[int] = field(default_factory=list)
    missing_out_days_ago: list[int] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Shift:
    """Horário de entrada e saída da jornada."""

    start: time
    end: time


@dataclass(frozen=True, slots=True)
class Person:
    """Linha da tabela de pessoas do seed."""

    id: str
    name: str
    department: str
    job_title: str
    role: EmployeeRole
    manager_id: str | None
    shift: Shift
    profile: Profile = field(default_factory=Profile)


ENG = Shift(time(9, 0), time(18, 0))
SALES = Shift(time(8, 0), time(17, 0))
FIN = Shift(time(10, 0), time(19, 0))
E, M, H = EmployeeRole.EMPLOYEE, EmployeeRole.MANAGER, EmployeeRole.HR

PEOPLE = [
    Person("helena", "Helena Prado", "RH", "Analista de RH", H, None, ENG),
    Person("marcos", "Marcos Lima", "Engenharia", "Gerente de Engenharia", M, None, ENG),
    Person(
        "ana",
        "Ana Souza",
        "Engenharia",
        "Desenvolvedora",
        E,
        "marcos",
        ENG,
        Profile(extra_minutes=75),
    ),
    Person(
        "bruno",
        "Bruno Alves",
        "Engenharia",
        "Desenvolvedor",
        E,
        "marcos",
        ENG,
        Profile(late_minutes=30),
    ),
    Person(
        "carla",
        "Carla Dias",
        "Engenharia",
        "Designer",
        E,
        "marcos",
        ENG,
        Profile(absent_days_ago=[12], missing_out_days_ago=[5]),
    ),
    Person("paula", "Paula Nunes", "Vendas", "Gerente de Vendas", M, None, SALES),
    Person("diego", "Diego Rocha", "Vendas", "Executivo de Contas", E, "paula", SALES),
    Person(
        "elisa",
        "Elisa Moura",
        "Vendas",
        "Executiva de Contas",
        E,
        "paula",
        SALES,
        Profile(extra_minutes=20),
    ),
    Person(
        "fabio",
        "Fábio Teles",
        "Vendas",
        "SDR",
        E,
        "paula",
        SALES,
        Profile(late_minutes=10, absent_days_ago=[20, 21]),
    ),
    Person("rui", "Rui Costa", "Financeiro", "Gerente Financeiro", M, None, FIN),
    Person("gabi", "Gabriela Reis", "Financeiro", "Analista Financeira", E, "rui", FIN),
    Person(
        "hugo",
        "Hugo Farias",
        "Financeiro",
        "Analista Financeiro",
        E,
        "rui",
        FIN,
        Profile(extra_minutes=40),
    ),
]

BREAK_MINUTES = 60


def _at(base: time, delta_minutes: int) -> time:
    """Soma minutos a um horário (sem passar da meia-noite)."""
    total = base.hour * 60 + base.minute + delta_minutes
    return time(total // 60, total % 60)


def seed_demo_data(session: Session, today: date) -> None:
    """Insere funcionários, jornadas, marcações dos últimos 90 dias e férias."""
    # Gestores primeiro: a chave estrangeira de `manager_id` exige que o gestor já exista.
    ordered = sorted(PEOPLE, key=lambda p: p.manager_id is not None)
    for person in ordered:
        session.add(
            EmployeeRow(
                id=person.id,
                name=person.name,
                department=person.department,
                job_title=person.job_title,
                role=person.role.value,
                manager_id=person.manager_id,
                hired_on=today - timedelta(days=400 + 90 * len(person.id)),
            )
        )
    session.flush()
    for person in PEOPLE:
        _seed_schedule(session, person)
        _seed_entries(session, person, today)
        _seed_vacations(session, person, today)
    session.commit()


def _seed_schedule(session: Session, person: Person) -> None:
    """Jornada de segunda a sexta."""
    for weekday in range(5):
        session.add(
            WorkScheduleRow(
                employee_id=person.id,
                weekday=weekday,
                start=person.shift.start,
                end=person.shift.end,
                break_minutes=BREAK_MINUTES,
            )
        )


def _seed_entries(session: Session, person: Person, today: date) -> None:
    """Marcações dos dias úteis passados, com pequenas variações e os casos do perfil."""
    rng = random.Random(person.id)
    profile = person.profile
    for days_ago in range(HISTORY_DAYS, 0, -1):
        day = today - timedelta(days=days_ago)
        if day.weekday() >= 5 or days_ago in profile.absent_days_ago:
            continue
        late = profile.late_minutes if day.weekday() == 0 else 0
        clock_in = _at(person.shift.start, rng.randint(-5, 8) + late)
        clock_out = None
        if days_ago not in profile.missing_out_days_ago:
            clock_out = _at(person.shift.end, rng.randint(-4, 6) + profile.extra_minutes)
        session.add(
            TimeEntryRow(employee_id=person.id, day=day, clock_in=clock_in, clock_out=clock_out)
        )


def _seed_vacations(session: Session, person: Person, today: date) -> None:
    """Dois períodos: um antigo (parcialmente gozado) e o atual (ainda inteiro)."""
    rng = random.Random(f"vac-{person.id}")
    old_start = today - timedelta(days=730)
    current_start = today - timedelta(days=365)
    session.add(
        VacationRow(
            employee_id=person.id,
            accrual_start=old_start,
            accrual_end=current_start - timedelta(days=1),
            days_entitled=30,
            days_taken=rng.choice([10, 20, 30]),
        )
    )
    session.add(
        VacationRow(
            employee_id=person.id,
            accrual_start=current_start,
            accrual_end=today - timedelta(days=1),
            days_entitled=30,
            days_taken=0,
        )
    )
