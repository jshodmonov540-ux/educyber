import pytest
import docker
import uuid
import time
from backend.app.lab_engine.docker_client import docker_client_wrapper
from backend.app.lab_engine.schemas import DockerExecutionMode


@pytest.fixture(scope="module")
def real_docker_client():
    """Initializes and asserts connection to real Docker daemon."""
    client = docker.from_env(timeout=3)
    assert client.ping() is True, "Real Docker daemon must be running for this integration test."
    return client


@pytest.mark.asyncio
async def test_real_docker_10_point_verification(real_docker_client):
    """
    Controlled integration verification on REAL Docker Desktop:
    1. Container creation
    2. Container startup
    3. Actual Docker container ID
    4. Actual health/status inspection
    5. Resource limits
    6. Stop operation
    7. Container removal
    8. Network creation
    9. Network cleanup
    10. Failed provisioning recovery
    """
    # Force real docker mode
    docker_client_wrapper.init_client()
    assert docker_client_wrapper.execution_mode == DockerExecutionMode.REAL_DOCKER
    assert docker_client_wrapper.is_daemon_connected is True

    test_session_id = str(uuid.uuid4())
    test_image = "alpine:latest"

    # Ensure alpine:latest is available
    try:
        real_docker_client.images.get(test_image)
    except docker.errors.ImageNotFound:
        real_docker_client.images.pull(test_image)

    # -------------------------------------------------------------
    # 8. Network creation
    # -------------------------------------------------------------
    net_info = docker_client_wrapper.create_isolated_network(test_session_id)
    network_name = net_info["network_name"]
    network_id = net_info["network_id"]
    assert network_name == f"pca-net-{test_session_id[:8]}"
    assert len(network_id) >= 12

    # Verify network actually exists in Docker daemon
    docker_net = real_docker_client.networks.get(network_id)
    assert docker_net.name == network_name
    assert docker_net.attrs["Driver"] == "bridge"

    # -------------------------------------------------------------
    # 1. Container creation & 2. Container startup & 5. Resource limits
    # -------------------------------------------------------------
    provision_res = docker_client_wrapper.provision_and_start_container(
        session_id=test_session_id,
        image=test_image,
        network_name=network_name,
        cpu_limit=0.5,
        memory_mb=256,
        environment={"TEST_KEY": "pca_real_docker_test_val"},
        container_port=80,
        pids_limit=50,
        read_only_rootfs=False,
    )

    # 3. Actual Docker container ID
    container_id = provision_res["container_id"]
    assert len(container_id) == 64, f"Real Docker container ID must be 64-character SHA, got: {container_id}"
    assert provision_res["status"] == "running"
    assert provision_res["execution_mode"] == DockerExecutionMode.REAL_DOCKER
    assert provision_res["is_simulated"] is False

    # 4. Actual health/status inspection
    real_container = real_docker_client.containers.get(container_id)
    assert real_container.status in ["running", "created"]
    assert real_container.attrs["Config"]["Labels"]["pca.session_id"] == test_session_id

    # Verify resource quotas on real Docker daemon
    host_config = real_container.attrs["HostConfig"]
    assert host_config["Memory"] == 256 * 1024 * 1024
    assert host_config["NanoCpus"] == 500_000_000
    assert host_config["PidsLimit"] == 50
    assert "no-new-privileges:true" in host_config.get("SecurityOpt", [])

    # Stats inspection
    stats = docker_client_wrapper.get_container_stats(container_id)
    assert stats["execution_mode"] == DockerExecutionMode.REAL_DOCKER
    assert stats["is_simulated"] is False

    # -------------------------------------------------------------
    # 6. Stop operation
    # -------------------------------------------------------------
    stop_success = docker_client_wrapper.stop_container(container_id, timeout=2)
    assert stop_success is True

    real_container.reload()
    assert real_container.status in ["exited", "stopped"]

    # -------------------------------------------------------------
    # 7. Container removal
    # -------------------------------------------------------------
    host_port = provision_res["host_port"]
    term_success = docker_client_wrapper.terminate_container(container_id, host_port=host_port)
    assert term_success is True

    with pytest.raises(docker.errors.NotFound):
        real_docker_client.containers.get(container_id)

    # -------------------------------------------------------------
    # 9. Network cleanup
    # -------------------------------------------------------------
    remove_net_success = docker_client_wrapper.remove_network(network_id)
    assert remove_net_success is True

    with pytest.raises(docker.errors.NotFound):
        real_docker_client.networks.get(network_id)

    # -------------------------------------------------------------
    # 10. Failed provisioning recovery
    # -------------------------------------------------------------
    fail_session_id = str(uuid.uuid4())
    fail_net = docker_client_wrapper.create_isolated_network(fail_session_id)
    fail_net_id = fail_net["network_id"]

    with pytest.raises(Exception):
        # Attempting to run a non-existent image
        docker_client_wrapper.provision_and_start_container(
            session_id=fail_session_id,
            image="cyberacademy/nonexistent-image-xyz:latest",
            network_name=fail_net["network_name"],
        )

    # Ensure recovery cleanup
    docker_client_wrapper.remove_network(fail_net_id)
    with pytest.raises(docker.errors.NotFound):
        real_docker_client.networks.get(fail_net_id)
