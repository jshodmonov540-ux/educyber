import logging
from typing import Optional, Dict, Any
import httpx

from backend.app.core.config import settings
from backend.app.vm_engine.providers.base import (
    VMProvider,
    VMConfig,
    VMResult,
    VMMetrics,
    VMStatusInfo,
    VMProviderState,
)

logger = logging.getLogger("vm_engine.proxmox")


class ProxmoxVMProvider(VMProvider):
    """
    Official Proxmox VE 8.x REST API Client.
    Connects to the Proxmox cluster using dedicated least-privilege API Token credentials.
    All operations are strictly authorized and sanitized; passwords and tokens are never exposed.
    """

    def __init__(
        self,
        host: Optional[str] = None,
        port: int = 8006,
        user: Optional[str] = None,
        token_name: Optional[str] = None,
        token_value: Optional[str] = None,
        verify_ssl: Optional[bool] = None,
        default_node: str = "pve",
    ):
        self.host = host if host is not None else settings.PROXMOX_HOST
        self.port = port or settings.PROXMOX_PORT
        self.user = user if user is not None else settings.PROXMOX_USER
        self.token_name = token_name if token_name is not None else settings.PROXMOX_TOKEN_NAME
        self.token_value = token_value if token_value is not None else settings.PROXMOX_TOKEN_VALUE
        self.verify_ssl = verify_ssl if verify_ssl is not None else settings.PROXMOX_VERIFY_SSL
        self.default_node = default_node or settings.PROXMOX_DEFAULT_NODE

        if self.host:
            self._validate_host(self.host)

    @staticmethod
    def _validate_host(host: str) -> None:
        """Validates Proxmox host against SSRF targets and URL injection."""
        import ipaddress
        cleaned = host.strip()
        if any(ch in cleaned for ch in ["/", "\\", "@", "?", "#", " "]):
            raise ValueError("Invalid Proxmox host format: forbidden characters detected.")
        try:
            ip = ipaddress.ip_address(cleaned)
            if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
                raise ValueError(f"Proxmox host IP '{cleaned}' is not permitted (link-local/unspecified).")
            if ip.is_loopback and settings.APP_ENV == "production":
                raise ValueError("Loopback Proxmox host is forbidden in production.")
        except ValueError as e:
            if "not permitted" in str(e) or "forbidden" in str(e):
                raise
            # Hostname string — ensure non-empty and no scheme
            if "://" in cleaned or not cleaned:
                raise ValueError("Invalid Proxmox hostname.")

    @property
    def provider_type(self) -> str:
        return "proxmox"

    @property
    def is_available(self) -> bool:
        """Returns True only when host and token credentials are fully configured."""
        return bool(self.host and self.user and self.token_name and self.token_value)

    def _get_base_url(self) -> str:
        if not self.host:
            raise RuntimeError("Proxmox host is not configured.")
        return f"https://{self.host}:{self.port}/api2/json"

    def _get_auth_headers(self) -> Dict[str, str]:
        if not (self.user and self.token_name and self.token_value):
            raise RuntimeError("Proxmox API Token credentials are not configured.")
        return {
            "Authorization": f"PVEAPIToken={self.user}!{self.token_name}={self.token_value}",
            "Accept": "application/json",
        }

    async def _request(
        self,
        method: str,
        path: str,
        data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self.is_available:
            raise RuntimeError("Proxmox VE hypervisor is unconfigured or offline.")

        url = f"{self._get_base_url()}{path}"
        headers = self._get_auth_headers()

        async with httpx.AsyncClient(verify=self.verify_ssl, timeout=30.0) as client:
            try:
                response = await client.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=data if method in ["POST", "PUT"] else None,
                    params=params,
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Proxmox API HTTP error [{e.response.status_code}] on {path}")
                raise RuntimeError(f"Proxmox API call failed with status {e.response.status_code}")
            except Exception as e:
                logger.error(f"Proxmox API connection failure: {type(e).__name__}")
                raise RuntimeError(f"Proxmox connection failed: {type(e).__name__}")

    async def create_vm(self, config: VMConfig) -> VMResult:
        """Clones a configured template VM or allocates a new QEMU guest."""
        node = config.node or self.default_node
        template_vmid = config.template_id or "9000"

        # 1. Fetch next available VMID
        vmid_resp = await self._request("GET", "/cluster/nextid")
        new_vmid = str(vmid_resp.get("data"))

        # 2. Clone from template
        clone_payload = {
            "newid": new_vmid,
            "name": config.vm_name,
            "full": 1,
            "cores": config.cpu_cores,
            "memory": config.memory_mb,
        }
        await self._request("POST", f"/nodes/{node}/qemu/{template_vmid}/clone", data=clone_payload)

        return VMResult(
            success=True,
            provider_vm_id=new_vmid,
            provider_type=self.provider_type,
            status=VMProviderState.PROVISIONING,
            ip_address=None,
            ssh_port=22,
            ssh_user=config.ssh_user,
            is_ssh_ready=False,
            message=f"Cloned VM {new_vmid} from template {template_vmid} on node {node}",
            is_simulated=False,
        )

    async def start_vm(self, provider_vm_id: str, node: Optional[str] = None) -> VMResult:
        n = node or self.default_node
        await self._request("POST", f"/nodes/{n}/qemu/{provider_vm_id}/status/start")
        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.STARTING,
            message=f"VM {provider_vm_id} startup command issued on node {n}",
            is_simulated=False,
        )

    async def stop_vm(self, provider_vm_id: str, node: Optional[str] = None, force: bool = False) -> VMResult:
        n = node or self.default_node
        action = "stop" if force else "shutdown"
        await self._request("POST", f"/nodes/{n}/qemu/{provider_vm_id}/status/{action}")
        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.STOPPING,
            message=f"VM {provider_vm_id} {action} command issued",
            is_simulated=False,
        )

    async def restart_vm(self, provider_vm_id: str, node: Optional[str] = None) -> VMResult:
        n = node or self.default_node
        await self._request("POST", f"/nodes/{n}/qemu/{provider_vm_id}/status/reboot")
        return VMResult(
            success=True,
            provider_vm_id=provider_vm_id,
            provider_type=self.provider_type,
            status=VMProviderState.RESTARTING,
            message=f"VM {provider_vm_id} reboot command issued",
            is_simulated=False,
        )

    async def get_vm_status(self, provider_vm_id: str, node: Optional[str] = None) -> VMStatusInfo:
        n = node or self.default_node
        resp = await self._request("GET", f"/nodes/{n}/qemu/{provider_vm_id}/status/current")
        data = resp.get("data", {})
        pve_status = data.get("status", "unknown")

        state_map = {
            "running": VMProviderState.RUNNING,
            "stopped": VMProviderState.STOPPED,
            "paused": VMProviderState.STOPPED,
        }
        mapped_state = state_map.get(pve_status, VMProviderState.UNKNOWN)
        ip = await self.get_vm_ip(provider_vm_id, n)

        return VMStatusInfo(
            provider_vm_id=provider_vm_id,
            status=mapped_state,
            ip_address=ip,
            is_ssh_ready=bool(ip and mapped_state == VMProviderState.RUNNING),
            is_simulated=False,
            message=f"Proxmox status: {pve_status}",
        )

    async def get_vm_ip(self, provider_vm_id: str, node: Optional[str] = None) -> Optional[str]:
        n = node or self.default_node
        try:
            resp = await self._request("GET", f"/nodes/{n}/qemu/{provider_vm_id}/agent/network-get-interfaces")
            interfaces = resp.get("data", {}).get("result", [])
            for iface in interfaces:
                if iface.get("name") in ["lo", "docker0"]:
                    continue
                for ip_info in iface.get("ip-addresses", []):
                    if ip_info.get("ip-address-type") == "ipv4":
                        ip = ip_info.get("ip-address")
                        if ip and not ip.startswith("127."):
                            return ip
        except Exception:
            pass
        return None

    async def destroy_vm(self, provider_vm_id: str, node: Optional[str] = None) -> bool:
        n = node or self.default_node
        try:
            # Force stop first if running
            try:
                await self.stop_vm(provider_vm_id, n, force=True)
            except Exception:
                pass
            await self._request("DELETE", f"/nodes/{n}/qemu/{provider_vm_id}?purge=1&destroy-unreferenced-disks=1")
            return True
        except Exception as e:
            logger.error(f"Failed to destroy Proxmox VM {provider_vm_id}: {str(e)}")
            return False

    async def get_vm_metrics(self, provider_vm_id: str, node: Optional[str] = None) -> VMMetrics:
        n = node or self.default_node
        resp = await self._request("GET", f"/nodes/{n}/qemu/{provider_vm_id}/status/current")
        data = resp.get("data", {})

        cpu_val = float(data.get("cpu", 0.0)) * 100.0
        mem_val = float(data.get("mem", 0)) / (1024 * 1024)
        disk_val = float(data.get("disk", 0)) / (1024 * 1024)
        uptime = int(data.get("uptime", 0))
        is_running = data.get("status") == "running"

        return VMMetrics(
            provider_vm_id=provider_vm_id,
            cpu_usage_percent=round(cpu_val, 2),
            memory_usage_mb=round(mem_val, 2),
            storage_usage_mb=round(disk_val, 2),
            uptime_seconds=uptime,
            is_running=is_running,
        )
