import pytest
from fastapi import HTTPException

from backend.app.models.lab import LabSessionStatus
from backend.app.lab_engine.service import DockerLabEngineService


def test_state_machine_all_nine_states_exist():
    """
    Verifies that all 9 formal states exist in LabSessionStatus:
    1. PENDING
    2. PROVISIONING
    3. STARTING
    4. RUNNING
    5. STOPPING
    6. STOPPED
    7. FAILED
    8. EXPIRED
    9. TERMINATED
    """
    expected_states = {
        "pending",
        "provisioning",
        "starting",
        "running",
        "stopping",
        "stopped",
        "failed",
        "expired",
        "terminated",
    }
    actual_states = {s.value for s in LabSessionStatus}
    assert actual_states == expected_states, f"Expected 9 states, got: {actual_states}"
    assert len(actual_states) == 9


def test_state_machine_all_valid_transitions():
    """
    Tests all valid state transitions in the state machine matrix.
    """
    valid_pairs = [
        # From PENDING
        ("pending", "provisioning"),
        ("pending", "failed"),
        ("pending", "terminated"),
        # From PROVISIONING
        ("provisioning", "starting"),
        ("provisioning", "failed"),
        ("provisioning", "terminated"),
        # From STARTING
        ("starting", "running"),
        ("starting", "failed"),
        ("starting", "terminated"),
        # From RUNNING
        ("running", "stopping"),
        ("running", "expired"),
        ("running", "failed"),
        ("running", "terminated"),
        # From STOPPING
        ("stopping", "stopped"),
        ("stopping", "failed"),
        ("stopping", "terminated"),
        # From STOPPED
        ("stopped", "starting"),
        ("stopped", "terminated"),
        # From FAILED
        ("failed", "provisioning"),
        ("failed", "terminated"),
        # From EXPIRED
        ("expired", "terminated"),
        # Idempotent (same to same)
        ("running", "running"),
        ("stopped", "stopped"),
    ]

    for from_st, to_st in valid_pairs:
        # Should not raise exception
        DockerLabEngineService._validate_transition(from_st, to_st)


def test_state_machine_forbidden_transitions():
    """
    Tests forbidden state transitions and asserts HTTPException 400.
    """
    invalid_pairs = [
        ("terminated", "running"),
        ("terminated", "pending"),
        ("terminated", "starting"),
        ("terminated", "stopped"),
        ("expired", "running"),
        ("expired", "stopping"),
        ("pending", "running"),
        ("pending", "stopped"),
        ("stopped", "running"),  # must go stopped -> starting -> running
        ("stopped", "stopping"),
        ("stopping", "running"),
        ("failed", "running"),
        ("failed", "stopping"),
    ]

    for from_st, to_st in invalid_pairs:
        with pytest.raises(HTTPException) as exc_info:
            DockerLabEngineService._validate_transition(from_st, to_st)
        assert exc_info.value.status_code == 400, f"Transition {from_st} -> {to_st} must return 400"
