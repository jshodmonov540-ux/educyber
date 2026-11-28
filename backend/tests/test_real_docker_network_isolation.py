import pytest
import docker
import uuid

from backend.app.lab_engine.docker_client import docker_client_wrapper
from backend.app.lab_engine.schemas import DockerExecutionMode


@pytest.fixture(scope="module")
def real_docker():
    client = docker.from_env(timeout=3)
    assert client.ping() is True
    # Ensure alpine:latest is cached
    try:
        client.images.get("alpine:latest")
    except docker.errors.ImageNotFound:
        client.images.pull("alpine:latest")
    return client


@pytest.mark.asyncio
async def test_real_network_isolation_between_student_containers(real_docker):
    """
    REAL DOCKER NETWORK ISOLATION TEST 1:
    Spin up two separate student containers on two separate isolated bridge networks.
    Assert that Container A CANNOT reach Container B via IP or hostname.
    """
    docker_client_wrapper.init_client()
    assert docker_client_wrapper.execution_mode == DockerExecutionMode.REAL_DOCKER

    session_a = str(uuid.uuid4())
    session_b = str(uuid.uuid4())

    net_a = docker_client_wrapper.create_isolated_network(session_a)
    net_b = docker_client_wrapper.create_isolated_network(session_b)

    c_a_res = docker_client_wrapper.provision_and_start_container(
        session_id=session_a,
        image="alpine:latest",
        network_name=net_a["network_name"],
        container_port=80,
    )
    c_b_res = docker_client_wrapper.provision_and_start_container(
        session_id=session_b,
        image="alpine:latest",
        network_name=net_b["network_name"],
        container_port=80,
    )

    try:
        c_a = real_docker.containers.get(c_a_res["container_id"])
        c_b = real_docker.containers.get(c_b_res["container_id"])

        # Inspect Container B's IP on its isolated network
        c_b.reload()
        c_b_ip = c_b.attrs["NetworkSettings"]["Networks"][net_b["network_name"]]["IPAddress"]
        assert c_b_ip, "Container B must have an IP address on its network"

        # Attempt to ping/nc from Container A to Container B's private IP
        # Should timeout or fail with exit code != 0
        exec_res = c_a.exec_run(f"nc -z -w 2 {c_b_ip} 80")
        assert exec_res.exit_code != 0, f"Cross-tenant network access should fail! Exit code: {exec_res.exit_code}, Output: {exec_res.output}"

        # Attempt ping with 1 packet and 2s timeout
        ping_res = c_a.exec_run(f"ping -c 1 -W 2 {c_b_ip}")
        assert ping_res.exit_code != 0, f"Ping across isolated student networks must fail! Output: {ping_res.output}"

    finally:
        docker_client_wrapper.terminate_container(c_a_res["container_id"], host_port=c_a_res["host_port"])
        docker_client_wrapper.terminate_container(c_b_res["container_id"], host_port=c_b_res["host_port"])
        docker_client_wrapper.remove_network(net_a["network_id"])
        docker_client_wrapper.remove_network(net_b["network_id"])


@pytest.mark.asyncio
async def test_real_container_cannot_reach_internal_services(real_docker):
    """
    REAL DOCKER NETWORK ISOLATION TEST 2:
    Probe PostgreSQL (5432), Redis (6379), and Docker daemon (2375) from inside the student container.
    Assert that the student container CANNOT access these internal infrastructure services.
    """
    docker_client_wrapper.init_client()
    session_id = str(uuid.uuid4())
    net = docker_client_wrapper.create_isolated_network(session_id)

    c_res = docker_client_wrapper.provision_and_start_container(
        session_id=session_id,
        image="alpine:latest",
        network_name=net["network_name"],
        container_port=80,
    )

    try:
        c = real_docker.containers.get(c_res["container_id"])
        c.reload()
        gateway_ip = c.attrs["NetworkSettings"]["Networks"][net["network_name"]]["Gateway"]

        # 1. Probe PostgreSQL 5432 on bridge gateway
        pg_res = c.exec_run(f"nc -z -w 2 {gateway_ip} 5432")
        assert pg_res.exit_code != 0, f"Container must NOT be able to connect to PostgreSQL port 5432 on gateway ({gateway_ip})"

        # 2. Probe Redis 6379 on bridge gateway
        redis_res = c.exec_run(f"nc -z -w 2 {gateway_ip} 6379")
        assert redis_res.exit_code != 0, f"Container must NOT be able to connect to Redis port 6379 on gateway ({gateway_ip})"

        # 3. Probe Docker Daemon API 2375/2376 on gateway
        docker_res = c.exec_run(f"nc -z -w 2 {gateway_ip} 2375")
        assert docker_res.exit_code != 0, "Container must NOT be able to reach Docker management socket via TCP"

        # 4. Confirm no Docker named pipe or socket file inside container
        sock_check = c.exec_run("ls -la /var/run/docker.sock")
        assert sock_check.exit_code != 0, "Docker socket must NOT exist inside student container"

    finally:
        docker_client_wrapper.terminate_container(c_res["container_id"], host_port=c_res["host_port"])
        docker_client_wrapper.remove_network(net["network_id"])


@pytest.mark.asyncio
async def test_real_container_internal_network_policy_enforcement(real_docker):
    """
    REAL DOCKER NETWORK ISOLATION TEST 3:
    Create a lab network with internal=True and verify that outbound internet traffic
    (e.g. 8.8.8.8) is completely blocked.
    """
    session_id = str(uuid.uuid4())
    network_name = f"pca-internal-test-{session_id[:8]}"

    # Create network with internal=True
    net = real_docker.networks.create(
        name=network_name,
        driver="bridge",
        internal=True,
    )

    try:
        container = real_docker.containers.create(
            image="alpine:latest",
            name=f"pca-intern-c-{session_id[:8]}",
            network=network_name,
            detach=True,
            command=["sleep", "3600"],
        )
        container.start()
        container.reload()

        # Ping 8.8.8.8 from internal network should fail with 100% packet loss
        ping_res = container.exec_run("ping -c 2 -W 2 8.8.8.8")
        assert ping_res.exit_code != 0, f"Internal network must block all outbound traffic! Output: {ping_res.output}"

        container.stop(timeout=2)
        container.remove(force=True)
    finally:
        net.remove()


@pytest.mark.asyncio
async def test_real_container_filesystem_and_privilege_isolation(real_docker):
    """
    REAL DOCKER SECURITY TEST 4:
    Inspect container host configuration and verify:
    - privileged is False
    - no host binds/volumes mounted
    - no-new-privileges is set
    - cap_drop ALL is enforced
    """
    docker_client_wrapper.init_client()
    session_id = str(uuid.uuid4())
    net = docker_client_wrapper.create_isolated_network(session_id)

    c_res = docker_client_wrapper.provision_and_start_container(
        session_id=session_id,
        image="alpine:latest",
        network_name=net["network_name"],
        container_port=80,
    )

    try:
        c = real_docker.containers.get(c_res["container_id"])
        host_cfg = c.attrs["HostConfig"]

        # 1. Privileged mode disabled
        assert host_cfg["Privileged"] is False, "Student container must NEVER run in privileged mode"

        # 2. Host filesystem mounts absent
        assert host_cfg.get("Binds") is None or len(host_cfg["Binds"]) == 0, "No host filesystem directories should be mounted"

        # 3. no-new-privileges active
        assert "no-new-privileges:true" in host_cfg.get("SecurityOpt", [])

        # 4. Capabilities dropped
        assert "ALL" in host_cfg.get("CapDrop", [])

        # 5. Verify unprivileged kernel actions fail inside container (e.g. attempting to mknod /dev/test_device)
        mknod_res = c.exec_run("mknod /tmp/test_dev c 1 3")
        assert mknod_res.exit_code != 0, "Dropping CAP_MKNOD must prevent creating device nodes"

    finally:
        docker_client_wrapper.terminate_container(c_res["container_id"], host_port=c_res["host_port"])
        docker_client_wrapper.remove_network(net["network_id"])
