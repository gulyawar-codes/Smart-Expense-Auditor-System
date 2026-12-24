from datetime import date, timedelta
from itertools import count

# Stay off leftover 2026 demo and rehearsal dates in the shared database.
_WEEKDAY_BASE = date(2024, 1, 5)  # Friday
_WEEKEND_BASE = date(2024, 1, 6)  # Saturday
_weekday_seq = count()
_weekend_seq = count()


def unique_weekday() -> str:
    return (_WEEKDAY_BASE + timedelta(days=7 * next(_weekday_seq))).isoformat()


def unique_weekend() -> str:
    return (_WEEKEND_BASE + timedelta(days=7 * next(_weekend_seq))).isoformat()
