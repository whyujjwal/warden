import re
from datetime import UTC, datetime, timedelta

_DURATION_RE = re.compile(r"^(\d+)(s|m|h|d)$")

_UNITS = {
    "s": lambda n: timedelta(seconds=n),
    "m": lambda n: timedelta(minutes=n),
    "h": lambda n: timedelta(hours=n),
    "d": lambda n: timedelta(days=n),
}


def parse_timeout(value: str | None, default_minutes: int = 15) -> timedelta:
    if not value:
        return timedelta(minutes=default_minutes)

    match = _DURATION_RE.match(value.strip().lower())
    if not match:
        raise ValueError(f"Invalid timeout format: {value!r} (expected e.g. 15m, 1h, 30s)")

    amount, unit = match.groups()
    return _UNITS[unit](int(amount))


def expires_at(value: str | None, *, now: datetime | None = None) -> datetime:
    base = now or datetime.now(UTC)
    return base + parse_timeout(value)
