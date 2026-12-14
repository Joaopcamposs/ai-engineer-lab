"""Férias: períodos aquisitivos e saldo."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class VacationPeriod:
    """Período aquisitivo de férias com os dias a que dá direito e os já gozados."""

    accrual_start: date
    accrual_end: date
    days_entitled: int
    days_taken: int

    @property
    def days_left(self) -> int:
        """Dias ainda disponíveis (nunca negativo)."""
        return max(0, self.days_entitled - self.days_taken)
