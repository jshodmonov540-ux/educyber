import pytest
import uuid
from backend.app.lab_engine.docker_client import DockerClientWrapper
from backend.app.lab_engine.schemas import DockerExecutionMode
from backend.app.core.config import settings


def test_simulation_mode_explicit_markers():
    """
    Verifies that Simulation mode:
    1. Explicitly identifies itself as SIMULATION.
    2. Marks is_simulated=True.
    3. Prefixes container IDs with 'sim-fake-c-'.
    4. Never claims real container infrastructure data.
    """
    wrapper = DockerClientWrapper()
    # Force simulation mode
    wrapper._execution_mode = DockerExecutionMode.SIMULATION
    wrapper._is_daemon_connected = False

    session_id = str(uuid.uuid4())
    net_res = wrapper.create_isolated_network(session_id)
    assert net_res["execution_mode"] == DockerExecutionMode.SIMULATION
    assert net_res["is_simulated"] is True
    assert net_res["network_id"].startswith("sim-fake-net-")

    c_res = wrapper.provision_and_start_container(
        session_id=session_id,
        image="cyberacademy/test-image:latest",
        network_name=net_res["network_name"],
        cpu_limit=1.0,
        memory_mb=512,
    )
    assert c_res["execution_mode"] == DockerExecutionMode.SIMULATION
    assert c_res["is_simulated"] is True
    assert c_res["status"] == "simulated_running"
    assert c_res["container_id"].startswith("sim-fake-c-")

    # Stats inspection
    stats = wrapper.get_container_stats(c_res["container_id"])
    assert stats["execution_mode"] == DockerExecutionMode.SIMULATION
    assert stats["is_simulated"] is True

    # Stop and terminate
    assert wrapper.stop_container(c_res["container_id"]) is True
    assert wrapper.terminate_container(c_res["container_id"]) is True
    assert wrapper.remove_network(net_res["network_id"]) is True


def test_docker_unavailable_strict_rejection():
    """
    Verifies that when Docker daemon is offline and simulation is disallowed (production rule):
    1. Execution mode is DOCKER_UNAVAILABLE.
    2. It strictly raises RuntimeError.
    3. Production never silently falls back to simulation.
    """
    wrapper = DockerClientWrapper()
    wrapper._execution_mode = DockerExecutionMode.DOCKER_UNAVAILABLE
    wrapper._is_daemon_connected = False

    session_id = str(uuid.uuid4())
    with pytest.raises(RuntimeError) as exc_net:
        wrapper.create_isolated_network(session_id)
    assert "DOCKER_UNAVAILABLE" in str(exc_net.value) or "unavailable" in str(exc_net.value)

    with pytest.raises(RuntimeError) as exc_prov:
        wrapper.provision_and_start_container(
            session_id=session_id,
            image="cyberacademy/test-image:latest",
            network_name="test-net",
        )
    assert "DOCKER_UNAVAILABLE" in str(exc_prov.value) or "unavailable" in str(exc_prov.value)
