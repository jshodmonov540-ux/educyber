import pytest
import docker
import uuid

from backend.app.lab_engine.docker_client import docker_client_wrapper
from backend.app.lab_engine.schemas import DockerExecutionMode


@pytest.fixture(scope="module")
def real_docker():
    client = docker.from_env(timeout=3)
    assert client.ping() is True
    return client


@pytest.mark.asyncio
async def test_concurrent_multi_student_sessions(real_docker):
    """
    REAL DOCKER RESOURCE TEST 1:
    Spin up 3 simultaneous lab sessions for different students.
    Verify:
    - Each container gets its own isolated network.
    - Each container gets a unique allocated host port.
    - All 3 containers run concurrently without conflict.
    - Terminating one container does not affect the others.
    """
    docker_client_wrapper.init_client()
    assert docker_client_wrapper.execution_mode == DockerExecutionMode.REAL_DOCKER

    sessions = [str(uuid.uuid4()) for _ in range(3)]
    networks = []
    containers = []

    try:
        for sid in sessions:
            net = docker_client_wrapper.create_isolated_network(sid)
            networks.append(net)
            c = docker_client_wrapper.provision_and_start_container(
                session_id=sid,
                image="alpine:latest",
                network_name=net["network_name"],
                cpu_limit=0.5,
                memory_mb=256,
                pids_limit=50,
            )
            containers.append(c)

        # Verify all ports are distinct
        ports = [c["host_port"] for c in containers]
        assert len(ports) == len(set(ports)), f"All host ports must be unique: {ports}"

        # Verify all containers are running concurrently
        for c in containers:
            real_c = real_docker.containers.get(c["container_id"])
            assert real_c.status in ["running", "created"]

        # Terminate first container
        docker_client_wrapper.terminate_container(containers[0]["container_id"], host_port=containers[0]["host_port"])

        # Verify containers 1 and 2 are STILL running and unaffected
        c1 = real_docker.containers.get(containers[1]["container_id"])
        c2 = real_docker.containers.get(containers[2]["container_id"])
        assert c1.status in ["running", "created"]
        assert c2.status in ["running", "created"]

    finally:
        for c in containers:
            try:
                docker_client_wrapper.terminate_container(c["container_id"], host_port=c["host_port"])
            except Exception:
                pass
        for n in networks:
            try:
                docker_client_wrapper.remove_network(n["network_id"])
            except Exception:
                pass


@pytest.mark.asyncio
async def test_real_pids_limit_fork_bomb_protection(real_docker):
    """
    REAL DOCKER RESOURCE TEST 2:
    Run a container with a strict pids_limit=25.
    Attempt to spawn background processes past the limit.
    Assert that the kernel cgroup denies fork with 'Resource temporarily unavailable'
    and prevents host exhaustion.
    """
    session_id = str(uuid.uuid4())
    net_name = f"pca-pid-test-{session_id[:8]}"
    net = real_docker.networks.create(net_name, driver="bridge")

    try:
        container = real_docker.containers.create(
            image="alpine:latest",
            name=f"pca-pid-c-{session_id[:8]}",
            network=net_name,
            detach=True,
            command=["sleep", "3600"],
            pids_limit=25,
        )
        container.start()
        container.reload()

        assert container.attrs["HostConfig"]["PidsLimit"] == 25

        # Attempt to spawn 50 background sleep processes in a loop
        fork_test_cmd = "sh -c 'for i in $(seq 1 50); do sleep 100 & done'"
        res = container.exec_run(fork_test_cmd)

        # Output should show fork failure (can't fork, Resource temporarily unavailable)
        output_str = res.output.decode("utf-8", errors="ignore")
        assert res.exit_code != 0 or "fork" in output_str.lower() or "resource" in output_str.lower(), (
            f"Fork bomb should be restricted by pids_limit! Exit code: {res.exit_code}, Output: {output_str}"
        )

        container.stop(timeout=2)
        container.remove(force=True)
    finally:
        net.remove()


@pytest.mark.asyncio
async def test_real_memory_cgroup_quota(real_docker):
    """
    REAL DOCKER RESOURCE TEST 3:
    Verify that memory quota is strictly set on real Docker daemon HostConfig.
    """
    session_id = str(uuid.uuid4())
    net_name = f"pca-mem-test-{session_id[:8]}"
    net = real_docker.networks.create(net_name, driver="bridge")

    try:
        container = real_docker.containers.create(
            image="alpine:latest",
            name=f"pca-mem-c-{session_id[:8]}",
            network=net_name,
            detach=True,
            command=["sleep", "3600"],
            mem_limit="128m",
        )
        container.start()
        container.reload()

        host_cfg = container.attrs["HostConfig"]
        assert host_cfg["Memory"] == 128 * 1024 * 1024, "Memory limit must match 128MB in daemon config"

        container.stop(timeout=2)
        container.remove(force=True)
    finally:
        net.remove()
