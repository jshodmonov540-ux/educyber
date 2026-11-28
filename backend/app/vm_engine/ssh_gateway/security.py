import ipaddress
import time
from collections import defaultdict, deque
from typing import Optional, Dict, Set, List
import uuid

from backend.app.core.config import settings


def _get_allowed_vm_networks() -> List[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    nets = []
    for raw in settings.ALLOWED_VM_SUBNETS.split(","):
        cleaned = raw.strip()
        if cleaned:
            nets.append(ipaddress.ip_network(cleaned, strict=False))
    return nets


def _get_allowed_ssh_ports() -> Set[int]:
    ports: Set[int] = set()
    for raw in settings.ALLOWED_SSH_PORTS.split(","):
        cleaned = raw.strip()
        if cleaned.isdigit():
            ports.add(int(cleaned))
    return ports or {22}


def validate_ssh_destination(ip_address: Optional[str], port: int) -> None:
    """
    Strict allowlist validator for SSH Gateway destinations.
    - Parses strictly as an IP literal (no DNS resolution -> prevents DNS rebinding).
    - Unwraps IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1).
    - Rejects loopback, link-local / cloud metadata, unspecified, multicast, and reserved IPs.
    - Enforces explicit membership in ALLOWED_VM_SUBNETS (rejects public IPs & other private subnets).
    - Enforces explicit port allowlist (ALLOWED_SSH_PORTS).
    """
    if not ip_address or not isinstance(ip_address, str):
        raise ValueError("SSH manzili (IP) aniqlanmagan.")

    raw_ip = ip_address.strip()
    # Reject zone IDs or hostnames
    if "%" in raw_ip:
        raise PermissionError("Noto'g'ri IP manzil formati (zone ID taqiqlangan).")

    try:
        ip = ipaddress.ip_address(raw_ip)
    except ValueError:
        raise PermissionError(
            f"Faqat aniq IP manzillarga ruxsat beriladi (DNS/hostname taqiqlangan): '{raw_ip}'"
        )

    # Unwrap IPv4-mapped IPv6 (::ffff:127.0.0.1 -> 127.0.0.1)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped

    if ip.is_loopback:
        raise PermissionError("Loopback (127.0.0.0/8, ::1) manzillariga SSH ulanishi taqiqlangan.")
    if ip.is_link_local:
        raise PermissionError("Link-local / Cloud Metadata (169.254.0.0/16, fe80::/10) manzillariga ulanish taqiqlangan.")
    if ip.is_unspecified or ip.is_multicast or ip.is_reserved:
        raise PermissionError("Ruxsat etilmagan tarmoq manzili (unspecified/multicast/reserved).")

    allowed_nets = _get_allowed_vm_networks()
    if not any(ip.version == net.version and ip in net for net in allowed_nets):
        raise PermissionError(
            f"Manzil ({ip}) ruxsat etilgan VM tarmoqlari ro'yxatida (allowlist) mavjud emas."
        )

    allowed_ports = _get_allowed_ssh_ports()
    if port not in allowed_ports:
        raise PermissionError(
            f"Port ({port}) ruxsat etilgan SSH portlari ro'yxatida emas: {sorted(allowed_ports)}"
        )


def validate_websocket_origin(origin: Optional[str]) -> bool:
    """
    Validates WebSocket Origin header against trusted frontend origins to prevent
    Cross-Site WebSocket Hijacking (CSWSH).
    """
    allowed = {
        settings.FRONTEND_URL.rstrip("/"),
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    }
    if settings.APP_ENV != "production":
        allowed.add("http://test")
        allowed.add("http://testserver")

    if not origin:
        return settings.APP_ENV != "production"

    return origin.rstrip("/") in allowed


class VMGatewayConnectionTracker:
    """
    Tracks BOTH pre-authentication and authenticated WebSocket connections per VM and client IP,
    and rate-limits ticket issuance to protect against unauthenticated floods and brute-force DoS.
    """

    def __init__(self):
        self._active_ws: Dict[uuid.UUID, Set[str]] = defaultdict(set)
        self._preauth_ws_by_ip: Dict[str, Set[str]] = defaultdict(set)
        self._preauth_ws_by_vm: Dict[uuid.UUID, Set[str]] = defaultdict(set)
        self._ticket_requests: Dict[uuid.UUID, deque] = defaultdict(deque)

    def check_and_record_ticket_rate_limit(self, user_id: uuid.UUID) -> None:
        now = time.monotonic()
        window = self._ticket_requests[user_id]
        while window and (now - window[0]) > 60.0:
            window.popleft()
        if len(window) >= settings.VM_TICKET_RATE_LIMIT_PER_MIN:
            raise PermissionError(
                "Juda ko'p terminal ulanish so'rovlari (rate limit). Iltimos, bir daqiqadan so'ng urinib ko'ring."
            )
        window.append(now)

    def acquire_preauth_slot(self, client_ip: str, vm_id: uuid.UUID, conn_id: str) -> None:
        """
        Enforces connection limits BEFORE websocket.accept() / authentication completes,
        preventing unauthenticated connection exhaustion floods.
        """
        ip_set = self._preauth_ws_by_ip[client_ip]
        if len(ip_set) >= settings.MAX_PREAUTH_WS_PER_IP:
            raise PermissionError("Bir IP manzildan juda ko'p tasdiqlanmagan WebSocket ulanishlari.")

        total_vm_conns = len(self._active_ws[vm_id]) + len(self._preauth_ws_by_vm[vm_id])
        if total_vm_conns >= settings.MAX_WS_CONNECTIONS_PER_VM:
            raise PermissionError(
                f"Ushbu VM uchun maksimal ulanishlar limiti ({settings.MAX_WS_CONNECTIONS_PER_VM}) to'lgan."
            )

        ip_set.add(conn_id)
        self._preauth_ws_by_vm[vm_id].add(conn_id)

    def release_preauth_slot(self, client_ip: str, vm_id: uuid.UUID, conn_id: str) -> None:
        ip_set = self._preauth_ws_by_ip.get(client_ip)
        if ip_set:
            ip_set.discard(conn_id)
            if not ip_set:
                del self._preauth_ws_by_ip[client_ip]

        vm_set = self._preauth_ws_by_vm.get(vm_id)
        if vm_set:
            vm_set.discard(conn_id)
            if not vm_set:
                del self._preauth_ws_by_vm[vm_id]

    def promote_to_active_ws(self, client_ip: str, vm_id: uuid.UUID, conn_id: str) -> None:
        """Moves a pre-authenticated connection slot into the active authenticated pool."""
        self.release_preauth_slot(client_ip, vm_id, conn_id)
        self.acquire_ws_slot(vm_id, conn_id)

    def acquire_ws_slot(self, vm_id: uuid.UUID, conn_id: str) -> None:
        active = self._active_ws[vm_id]
        if len(active) >= settings.MAX_WS_CONNECTIONS_PER_VM:
            raise PermissionError(
                f"Ushbu VM uchun maksimal bir vaqtdagi terminal ulanishlari ({settings.MAX_WS_CONNECTIONS_PER_VM}) limitiga yetildi."
            )
        active.add(conn_id)

    def release_ws_slot(self, vm_id: uuid.UUID, conn_id: str) -> None:
        active = self._active_ws.get(vm_id)
        if active:
            active.discard(conn_id)
            if not active:
                del self._active_ws[vm_id]


gateway_tracker = VMGatewayConnectionTracker()
