import asyncio
import json
import uuid
from fastapi import FastAPI, WebSocket, status

from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal
from backend.app.vm_engine.ssh_gateway.ticket_manager import VMTicketManager
from backend.app.vm_engine.ssh_gateway.terminal_session import VMTerminalSession
from backend.app.vm_engine.ssh_gateway.security import (
    validate_websocket_origin,
    gateway_tracker,
)


ssh_gateway_app = FastAPI(
    title="Personal Cyber Academy — Dedicated SSH Gateway",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
)


@ssh_gateway_app.get("/healthz", tags=["system"])
async def gateway_healthz():
    return {"status": "ok", "service": "ssh_gateway"}


@ssh_gateway_app.websocket("/api/v1/ws/vms/{vm_id}/terminal")
async def vm_terminal_websocket(
    websocket: WebSocket,
    vm_id: uuid.UUID,
):
    """
    Isolated SSH Gateway WebSocket Terminal Endpoint.
    Runs in its own dedicated service/container separated from the main FastAPI backend.
    Security controls:
    1. Validates Origin header BEFORE accepting connection (CSWSH protection).
    2. Rejects credentials in URL query strings BEFORE accepting.
    3. Enforces pre-authentication connection limits (per-IP & per-VM) BEFORE accepting.
    4. Requires first JSON message {"type": "auth", "ticket": "vmt_..."} within strict timeout & 512B cap.
    5. Atomically consumes one-time ticket (anti-replay) and verifies ownership/RUNNING/expiration.
    """
    origin = websocket.headers.get("origin")
    if not validate_websocket_origin(origin):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    if "ticket" in websocket.query_params:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    client_ip = websocket.client.host if websocket.client else "unknown"
    conn_id = uuid.uuid4().hex
    preauth_acquired = False
    active_acquired = False

    try:
        gateway_tracker.acquire_preauth_slot(client_ip, vm_id, conn_id)
        preauth_acquired = True
    except PermissionError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()

    try:
        try:
            raw_msg = await asyncio.wait_for(
                websocket.receive_text(),
                timeout=settings.WS_AUTH_TIMEOUT_SECONDS,
            )
            if len(raw_msg) > 512:
                await websocket.send_text(
                    "\r\n\x1b[31m[AUTH ERROR]: Autentifikatsiya xabari hajmi juda katta.\x1b[0m\r\n"
                )
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return

            auth_payload = json.loads(raw_msg)
            if not isinstance(auth_payload, dict) or auth_payload.get("type") != "auth":
                await websocket.send_text(
                    "\r\n\x1b[31m[AUTH ERROR]: Birinchi xabar 'auth' turi bo'lishi shart.\x1b[0m\r\n"
                )
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return
            ticket = auth_payload.get("ticket", "")
        except Exception:
            try:
                await websocket.send_text(
                    "\r\n\x1b[31m[AUTH ERROR]: Autentifikatsiya kutish vaqti tugadi yoki noto'g'ri format.\x1b[0m\r\n"
                )
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            except Exception:
                pass
            return

        async with AsyncSessionLocal() as db:
            try:
                vm = await VMTicketManager.validate_and_consume_ticket(db, ticket)
                if vm.id != vm_id:
                    await websocket.send_text("\r\n\x1b[31m[ERROR]: Ticket VM mismatch.\x1b[0m\r\n")
                    await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                    return

                gateway_tracker.promote_to_active_ws(client_ip, vm.id, conn_id)
                preauth_acquired = False
                active_acquired = True

                session = VMTerminalSession(websocket, vm)
                await session.run()

            except Exception as e:
                try:
                    await websocket.send_text(f"\r\n\x1b[31m[AUTH ERROR]: {str(e)}\x1b[0m\r\n")
                    await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                except Exception:
                    pass
    finally:
        if preauth_acquired:
            gateway_tracker.release_preauth_slot(client_ip, vm_id, conn_id)
        if active_acquired:
            gateway_tracker.release_ws_slot(vm_id, conn_id)
