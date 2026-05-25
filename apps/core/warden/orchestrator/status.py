"""Task run lifecycle states."""

from enum import Enum


class RunStatus(str, Enum):
    PENDING = "pending"
    DELAYED = "delayed"
    QUEUED = "queued"
    EXECUTING = "executing"
    WAITING = "waiting"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    CANCELED = "canceled"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CRASHED = "crashed"
    EXPIRED = "expired"

    @property
    def is_terminal(self) -> bool:
        return self in {
            RunStatus.COMPLETED,
            RunStatus.CANCELED,
            RunStatus.FAILED,
            RunStatus.TIMED_OUT,
            RunStatus.CRASHED,
            RunStatus.EXPIRED,
        }


class StepStatus(str, Enum):
    PENDING = "pending"
    EXECUTING = "executing"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
