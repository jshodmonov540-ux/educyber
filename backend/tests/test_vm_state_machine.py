import pytest
from backend.app.models.vm import VMStatus
from backend.app.vm_engine.state_machine import (
    can_transition,
    validate_transition,
    InvalidStateTransitionError,
    VALID_TRANSITIONS,
)


def test_valid_vm_state_transitions():
    """Verifies that all standard legal VM lifecycle progressions are permitted."""
    valid_path = [
        (VMStatus.PENDING, VMStatus.PROVISIONING),
        (VMStatus.PROVISIONING, VMStatus.RUNNING),
        (VMStatus.RUNNING, VMStatus.STOPPING),
        (VMStatus.STOPPING, VMStatus.STOPPED),
        (VMStatus.STOPPED, VMStatus.STARTING),
        (VMStatus.STOPPED, VMStatus.RESTARTING),
        (VMStatus.STARTING, VMStatus.RUNNING),
        (VMStatus.RUNNING, VMStatus.RESTARTING),
        (VMStatus.RESTARTING, VMStatus.RUNNING),
        (VMStatus.RUNNING, VMStatus.EXPIRED),
        (VMStatus.EXPIRED, VMStatus.TERMINATING),
        (VMStatus.TERMINATING, VMStatus.TERMINATED),
    ]
    for src, dst in valid_path:
        assert can_transition(src.value, dst.value) is True
        validate_transition(src.value, dst.value)  # should not raise


def test_terminal_state_cannot_transition():
    """Terminal state TERMINATED must strictly reject all outgoing transitions."""
    for state in VMStatus:
        if state != VMStatus.TERMINATED:
            assert can_transition(VMStatus.TERMINATED.value, state.value) is False
            with pytest.raises(InvalidStateTransitionError):
                validate_transition(VMStatus.TERMINATED.value, state.value)


def test_illegal_shortcuts_rejected():
    """Verifies that illegal jumps in lifecycle are rejected."""
    illegal_jumps = [
        (VMStatus.PENDING, VMStatus.RUNNING),  # Cannot jump straight to running without provisioning
        (VMStatus.STOPPED, VMStatus.PROVISIONING),
        (VMStatus.RUNNING, VMStatus.PENDING),
        (VMStatus.EXPIRED, VMStatus.RUNNING),  # Expired VM cannot become running again without recreation
    ]
    for src, dst in illegal_jumps:
        assert can_transition(src.value, dst.value) is False
        with pytest.raises(InvalidStateTransitionError):
            validate_transition(src.value, dst.value)
