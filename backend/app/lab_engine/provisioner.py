import logging
from typing import Dict, Any, Optional
import uuid

from backend.app.lab_engine.docker_client import docker_client_wrapper

logger = logging.getLogger("educyber.lab_engine.provisioner")


class DockerProvisioner:
    """
    Handles isolation, resource quota enforcement, network isolation,
    and container instantiations for lab sessions.
    """

    DEFAULT_IMAGE = "cyberacademy/lab-base:latest"
    DEFAULT_PORT = 80
    DEFAULT_CPU = 1.0
    DEFAULT_MEMORY_MB = 512

    @classmethod
    def provision_session(
        cls,
        session_id: uuid.UUID,
        lab_config: Dict[str, Any],
        worker_id: Optional[str] = None
    ) -> Dict[str, Any]:
        sid_str = str(session_id)

        # Extract Docker config from Phase 6 Lab configuration schema
        docker_conf = lab_config.get("docker_config") or lab_config.get("environment") or {}
        image = docker_conf.get("image") or lab_config.get("image") or cls.DEFAULT_IMAGE
        cpu_limit = float(docker_conf.get("cpu_limit") or lab_config.get("cpu_limit") or cls.DEFAULT_CPU)
        memory_mb = int(docker_conf.get("memory_limit_mb") or lab_config.get("memory_limit_mb") or cls.DEFAULT_MEMORY_MB)
        env_vars = docker_conf.get("environment_variables") or {}
        pids_limit = int(docker_conf.get("pids_limit") or 100)
        read_only = bool(docker_conf.get("read_only_rootfs", False))

        # Port mapping
        exposed_ports = docker_conf.get("exposed_ports") or [cls.DEFAULT_PORT]
        container_port = exposed_ports[0] if exposed_ports else cls.DEFAULT_PORT

        logger.info(
            f"[DockerProvisioner] Provisioning session {sid_str} (image: {image}, "
            f"cpu: {cpu_limit}, mem: {memory_mb}MB, port: {container_port})"
        )

        # 1. Create isolated bridge network
        net_res = docker_client_wrapper.create_isolated_network(sid_str)
        network_name = net_res["network_name"]
        network_id = net_res["network_id"]

        # 2. Start container with sandboxing
        c_res = docker_client_wrapper.provision_and_start_container(
            session_id=sid_str,
            image=image,
            network_name=network_name,
            cpu_limit=cpu_limit,
            memory_mb=memory_mb,
            environment=env_vars,
            container_port=container_port,
            pids_limit=pids_limit,
            read_only_rootfs=read_only,
        )

        host_ip = c_res["host_ip"]
        host_port = c_res["host_port"]
        container_id = c_res["container_id"]

        connection_details = {
            "protocol": "http",
            "host": host_ip,
            "port": host_port,
            "container_internal_port": container_port,
            "network_name": network_name,
            "image": image,
            "access_instructions": f"Connect via browser to http://{host_ip}:{host_port} or use the web terminal button.",
        }

        return {
            "docker_container_id": container_id,
            "docker_network_id": network_id,
            "ip_address": host_ip,
            "port": host_port,
            "connection_details": connection_details,
            "execution_mode": c_res.get("execution_mode", "REAL_DOCKER"),
            "is_simulated": c_res.get("is_simulated", False),
        }
