"""Banco de horas: o cálculo fica no código, nunca a cargo do LLM (ele erra conta).

Modelo simplificado: uma marcação por dia (entrada e saída). O tempo trabalhado é o intervalo
entre elas menos o intervalo de descanso da jornada daquele dia.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


@dataclass(frozen=True, slots=True)
class WorkDay:
    """Jornada contratada para um dia da semana (0 = segunda)."""

    weekday: int
    start: time
    end: time
    break_minutes: int

    @property
    def expected_minutes(self) -> int:
        """Minutos de trabalho esperados no dia, já sem o intervalo."""
        return minutes_between(self.start, self.end) - self.break_minutes


@dataclass(frozen=True, slots=True)
class TimeEntry:
    """Marcação de ponto de um dia; sem saída significa marcação incompleta."""

    day: date
    clock_in: time
    clock_out: time | None


@dataclass(frozen=True, slots=True)
class HourBank:
    """Resultado do cálculo em um período."""

    worked_minutes: int
    expected_minutes: int
    absences: list[date]
    incomplete_days: list[date]

    @property
    def balance_minutes(self) -> int:
        """Saldo: positivo = horas a favor do funcionário, negativo = devendo."""
        return self.worked_minutes - self.expected_minutes


def minutes_between(start: time, end: time) -> int:
    """Minutos de `start` até `end` no mesmo dia."""
    base = date(2000, 1, 1)
    return int((datetime.combine(base, end) - datetime.combine(base, start)).total_seconds() // 60)


def compute_hour_bank(
    schedule: list[WorkDay], entries: list[TimeEntry], start: date, end: date
) -> HourBank:
    """Calcula o banco de horas de `start` a `end`, inclusive.

    - Dia útil sem marcação: falta (esperado entra, trabalhado é zero).
    - Marcação sem saída, ou com saída antes da entrada: dia incompleto; fica de fora do saldo
      e é listado, porque inventar horas seria pior do que avisar.
    - Marcação em dia sem jornada (ex.: sábado): tudo conta como hora extra.
    - Duas marcações no mesmo dia: vale a última da lista.
    """
    workdays = {w.weekday: w for w in schedule}
    by_day = {e.day: e for e in entries}
    worked = expected = 0
    absences: list[date] = []
    incomplete: list[date] = []
    day = start
    while day <= end:
        workday = workdays.get(day.weekday())
        entry = by_day.get(day)
        if entry is not None and (entry.clock_out is None or entry.clock_out <= entry.clock_in):
            incomplete.append(day)
        else:
            if workday is not None:
                expected += workday.expected_minutes
            if entry is not None and entry.clock_out is not None:
                span = minutes_between(entry.clock_in, entry.clock_out)
                worked += max(0, span - (workday.break_minutes if workday else 0))
            elif workday is not None:
                absences.append(day)
        day += timedelta(days=1)
    return HourBank(worked, expected, absences, incomplete)
