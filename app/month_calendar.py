"""Builds the month grid for the planner calendar.

The server prepares everything the template needs, so the calendar
works without client-side JavaScript.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class CalendarDay:
    day: date
    in_month: bool
    is_today: bool
    is_selected: bool
    total: int
    done: int

    @property
    def all_done(self) -> bool:
        return self.total > 0 and self.done == self.total


def grid_range(selected: date) -> tuple[date, date]:
    """First and last date shown in the 6-week grid (Monday first)."""
    first_of_month = selected.replace(day=1)
    start = first_of_month - timedelta(days=first_of_month.weekday())
    return start, start + timedelta(days=41)


def shift_month(value: date, months: int) -> date:
    """Same day in another month; clamps 31 Jan -> 28/29 Feb."""
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(value.day, last_day))


def build_weeks(
    selected: date,
    today: date,
    counts: dict[date, tuple[int, int]],
) -> list[list[CalendarDay]]:
    start, _ = grid_range(selected)
    weeks: list[list[CalendarDay]] = []

    for week_index in range(6):
        week = []
        for weekday in range(7):
            day = start + timedelta(days=week_index * 7 + weekday)
            total, done = counts.get(day, (0, 0))
            week.append(
                CalendarDay(
                    day=day,
                    in_month=day.month == selected.month,
                    is_today=day == today,
                    is_selected=day == selected,
                    total=total,
                    done=done,
                )
            )
        weeks.append(week)

    return weeks
