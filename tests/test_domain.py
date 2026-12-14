"""Fase 4: regras puras de banco de horas e de acesso, sem banco nem HTTP."""

from datetime import date, time

from lab.domain.hour_bank import TimeEntry, WorkDay, compute_hour_bank
from lab.domain.people import Employee, EmployeeRole, can_view
from lab.services.hr import format_minutes

# 2026-03-02 é segunda-feira.
MON, TUE, WED, SAT = date(2026, 3, 2), date(2026, 3, 3), date(2026, 3, 4), date(2026, 3, 7)
SCHEDULE = [WorkDay(d, time(9), time(18), 60) for d in range(5)]  # seg-sex, 8h líquidas


def entry(day: date, start: time, end: time | None) -> TimeEntry:
    return TimeEntry(day, start, end)


def test_exact_day_has_zero_balance() -> None:
    bank = compute_hour_bank(SCHEDULE, [entry(MON, time(9), time(18))], MON, MON)
    assert (bank.worked_minutes, bank.expected_minutes, bank.balance_minutes) == (480, 480, 0)


def test_overtime_and_lateness() -> None:
    entries = [entry(MON, time(9), time(19, 15)), entry(TUE, time(9, 30), time(18))]
    bank = compute_hour_bank(SCHEDULE, entries, MON, TUE)
    assert bank.balance_minutes == 75 - 30


def test_workday_without_entry_is_absence() -> None:
    bank = compute_hour_bank(SCHEDULE, [entry(MON, time(9), time(18))], MON, TUE)
    assert bank.absences == [TUE]
    assert bank.balance_minutes == -480


def test_missing_clock_out_is_incomplete_and_out_of_balance() -> None:
    bank = compute_hour_bank(SCHEDULE, [entry(MON, time(9), None)], MON, MON)
    assert bank.incomplete_days == [MON]
    assert bank.absences == []
    assert (bank.worked_minutes, bank.expected_minutes) == (0, 0)


def test_clock_out_before_clock_in_is_incomplete() -> None:
    bank = compute_hour_bank(SCHEDULE, [entry(MON, time(18), time(9))], MON, MON)
    assert bank.incomplete_days == [MON]


def test_work_on_weekend_is_all_overtime() -> None:
    bank = compute_hour_bank(SCHEDULE, [entry(SAT, time(10), time(14))], SAT, SAT)
    assert bank.balance_minutes == 240


def test_last_duplicate_entry_wins() -> None:
    entries = [entry(WED, time(9), time(12)), entry(WED, time(9), time(18))]
    assert compute_hour_bank(SCHEDULE, entries, WED, WED).balance_minutes == 0


def person(id: str, role: EmployeeRole, manager_id: str | None = None) -> Employee:
    return Employee(id, id, "X", "Y", role, manager_id, date(2020, 1, 1))


def test_access_rules() -> None:
    hr = person("hr", EmployeeRole.HR)
    boss = person("boss", EmployeeRole.MANAGER)
    boss_of_boss = person("top", EmployeeRole.MANAGER)
    report = person("report", EmployeeRole.EMPLOYEE, "boss")
    other = person("other", EmployeeRole.EMPLOYEE, "someone")
    assert can_view(hr, report) and can_view(hr, boss)
    assert can_view(report, report)
    assert can_view(boss, report)
    assert not can_view(report, boss)
    assert not can_view(boss, other)
    assert not can_view(boss_of_boss, report)  # só liderados diretos, não a cadeia


def test_manager_id_without_manager_role_gives_no_access() -> None:
    not_a_manager = person("peer", EmployeeRole.EMPLOYEE)
    report = person("report", EmployeeRole.EMPLOYEE, "peer")
    assert not can_view(not_a_manager, report)


def test_format_minutes() -> None:
    assert format_minutes(80) == "+1h20"
    assert format_minutes(-45) == "-0h45"
    assert format_minutes(0) == "0h00"
