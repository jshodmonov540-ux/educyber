from backend.app.models.vm import VMStatus


class InvalidStateTransitionError(ValueError):
    """Raised when an illegal or undefined VM state transition is attempted."""
    pass


VALID_TRANSITIONS = {
    VMStatus.PENDING: {
        VMStatus.PROVISIONING,
        VMStatus.FAILED,
        VMStatus.TERMINATED,
    },
    VMStatus.PROVISIONING: {
        VMStatus.STARTING,
        VMStatus.RUNNING,
        VMStatus.FAILED,
        VMStatus.TERMINATED,
    },
    VMStatus.STARTING: {
        VMStatus.RUNNING,
        VMStatus.FAILED,
        VMStatus.TERMINATED,
    },
    VMStatus.RUNNING: {
        VMStatus.STOPPING,
        VMStatus.RESTARTING,
        VMStatus.EXPIRED,
        VMStatus.FAILED,
        VMStatus.TERMINATING,
        VMStatus.TERMINATED,
    },
    VMStatus.STOPPING: {
        VMStatus.STOPPED,
        VMStatus.FAILED,
        VMStatus.TERMINATING,
        VMStatus.TERMINATED,
    },
    VMStatus.STOPPED: {
        VMStatus.STARTING,
        VMStatus.RESTARTING,
        VMStatus.RUNNING,
        VMStatus.EXPIRED,
        VMStatus.TERMINATING,
        VMStatus.TERMINATED,
    },
    VMStatus.RESTARTING: {
        VMStatus.RUNNING,
        VMStatus.FAILED,
        VMStatus.TERMINATING,
        VMStatus.TERMINATED,
    },
    VMStatus.FAILED: {
        VMStatus.PROVISIONING,
        VMStatus.TERMINATING,
        VMStatus.TERMINATED,
    },
    VMStatus.EXPIRED: {
        VMStatus.TERMINATING,
        VMStatus.TERMINATED,
    },
    VMStatus.TERMINATING: {
        VMStatus.TERMINATED,
        VMStatus.FAILED,
    },
    VMStatus.TERMINATED: set(),  # Terminal state: cannot transition out
}


def can_transition(current_state: str, next_state: str) -> bool:
    try:
        curr = VMStatus(current_state)
        nxt = VMStatus(next_state)
    except ValueError:
        return False
    return nxt in VALID_TRANSITIONS.get(curr, set())


def validate_transition(current_state: str, next_state: str) -> None:
    if not can_transition(current_state, next_state):
        raise InvalidStateTransitionError(
            f"Ruxsat berilmagan VM holat o'tishi: '{current_state}' -> '{next_state}' taqiqlangan."
        )
