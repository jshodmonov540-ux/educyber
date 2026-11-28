import asyncio
from datetime import datetime, timezone
import json
import logging
from typing import Optional
from fastapi import WebSocket, WebSocketDisconnect, status

from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal
from backend.app.models.vm import VirtualMachine, VMStatus
from backend.app.vm_engine.repository import VMRepository
from backend.app.vm_engine.ssh_gateway.security import validate_ssh_destination

logger = logging.getLogger("vm_engine.terminal")


class VMTerminalSession:
    """
    Bridges an authenticated browser WebSocket with an assigned student VM terminal.
    Supports:
    - Real SSH sessions via Paramiko (with strict destination validation & managed key auth)
    - High-fidelity simulated shell sessions when in SIMULATION mode
    - Periodic VM status & expiration enforcement (auto-disconnects on terminate/stop/expire)
    - Terminal resize protocol
    - Disconnect detection and resource cleanup
    """

    def __init__(self, websocket: WebSocket, vm: VirtualMachine):
        self.ws = websocket
        self.vm = vm
        self.is_active = False
        self._ssh_client = None
        self._channel = None

    async def _watch_vm_lifecycle(self):
        """Periodically checks DB to ensure VM is still RUNNING and unexpired."""
        while self.is_active:
            await asyncio.sleep(3.0)
            if not self.is_active:
                break
            try:
                async with AsyncSessionLocal() as db:
                    current_vm = await VMRepository.get_vm_by_id(db, self.vm.id)
                    now = datetime.now(timezone.utc)
                    if not current_vm or current_vm.status != VMStatus.RUNNING.value:
                        st = current_vm.status if current_vm else "deleted"
                        self.is_active = False
                        try:
                            await self.ws.send_text(
                                f"\r\n\x1b[33m[SESSION ENDED]: VM holati o'zgardi ({st}). Ulanish yopildi.\x1b[0m\r\n"
                            )
                            await self.ws.close(code=status.WS_1000_NORMAL_CLOSURE)
                        except Exception:
                            pass
                        break
                    exp = current_vm.expires_at
                    if exp.tzinfo is None:
                        exp = exp.replace(tzinfo=timezone.utc)
                    if exp <= now:
                        self.is_active = False
                        try:
                            await self.ws.send_text(
                                "\r\n\x1b[33m[SESSION EXPIRED]: Laboratoriya vaqti tugadi. Ulanish yopildi.\x1b[0m\r\n"
                            )
                            await self.ws.close(code=status.WS_1008_POLICY_VIOLATION)
                        except Exception:
                            pass
                        break
            except Exception as e:
                logger.debug(f"Lifecycle watcher check skipped: {type(e).__name__}")

    async def run(self):
        self.is_active = True
        watcher_task = asyncio.create_task(self._watch_vm_lifecycle())
        try:
            if self.vm.is_simulated or not self.vm.ip_address:
                await self._run_simulated_terminal()
            else:
                await self._run_real_ssh_terminal()
        except WebSocketDisconnect:
            logger.info(f"Student disconnected from terminal for VM {self.vm.id}")
        except Exception as e:
            logger.error(f"Terminal session error for VM {self.vm.id}: {type(e).__name__}")
            try:
                await self.ws.send_text(f"\r\n\x1b[31m[SSH GATEWAY ERROR]: {str(e)}\x1b[0m\r\n")
            except Exception:
                pass
        finally:
            self.is_active = False
            watcher_task.cancel()
            await self._cleanup()

    async def _cleanup(self):
        if self._channel:
            try:
                self._channel.close()
            except Exception:
                pass
            self._channel = None
        if self._ssh_client:
            try:
                self._ssh_client.close()
            except Exception:
                pass
            self._ssh_client = None

    async def _run_simulated_terminal(self):
        """Simulated interactive bash session for safe development and demonstration."""
        prompt = f"\x1b[32mstudent@cyberacademy-vm\x1b[0m:\x1b[34m~\x1b[0m$ "
        banner = (
            "\x1b[1;36m=====================================================\x1b[0m\r\n"
            "\x1b[1;33m[*] PERSONAL CYBER ACADEMY — VIRTUAL LAB TERMINAL\x1b[0m\r\n"
            f"\x1b[1;37m[*] Target: {self.vm.vm_name} (SIMULATED)\x1b[0m\r\n"
            f"\x1b[1;37m[*] Profile: {self.vm.resource_profile.upper()} ({self.vm.cpu_cores} vCPU, {self.vm.memory_mb}MB RAM)\x1b[0m\r\n"
            f"\x1b[1;37m[*] Assigned IP: {self.vm.ip_address or '10.200.0.15'}\x1b[0m\r\n"
            "\x1b[1;36m=====================================================\x1b[0m\r\n"
            "Ubuntu 24.04.1 LTS (GNU/Linux 6.8.0-generic x86_64)\r\n\r\n"
        )
        await self.ws.send_text(banner)
        await self.ws.send_text(prompt)

        current_line = ""

        while self.is_active:
            data = await self.ws.receive_text()

            # Check if JSON control message (e.g. resize)
            if data.startswith("{") and data.endswith("}"):
                try:
                    ctrl = json.loads(data)
                    if ctrl.get("type") == "resize":
                        continue
                except Exception:
                    pass

            for char in data:
                # Enter key (\r or \n)
                if char in ["\r", "\n"]:
                    await self.ws.send_text("\r\n")
                    cmd = current_line.strip()
                    current_line = ""
                    if cmd:
                        output = self._handle_sim_cmd(cmd)
                        if output:
                            await self.ws.send_text(output + "\r\n")
                    await self.ws.send_text(prompt)
                # Backspace (\x08 or \x7f)
                elif char in ["\x08", "\x7f"]:
                    if len(current_line) > 0:
                        current_line = current_line[:-1]
                        await self.ws.send_text("\b \b")
                # Ctrl+C (\x03)
                elif char == "\x03":
                    current_line = ""
                    await self.ws.send_text("^C\r\n")
                    await self.ws.send_text(prompt)
                # Printable chars
                elif ord(char) >= 32:
                    current_line += char
                    await self.ws.send_text(char)

    def _handle_sim_cmd(self, cmd: str) -> str:
        parts = cmd.split()
        root_cmd = parts[0].lower()
        if root_cmd == "whoami":
            return "student"
        elif root_cmd == "id":
            return "uid=1000(student) gid=1000(student) groups=1000(student),27(sudo)"
        elif root_cmd == "uname":
            return "Linux cyberacademy-vm 6.8.0-generic #1 SMP PREEMPT_DYNAMIC x86_64 GNU/Linux"
        elif root_cmd == "hostname":
            return "cyberacademy-vm"
        elif root_cmd in ["ls", "dir"]:
            return "lab_brief.txt  network_capture.pcap  tools"
        elif root_cmd == "pwd":
            return "/home/student"
        elif root_cmd == "cat":
            if len(parts) > 1 and "brief" in parts[1]:
                return "TASK 1: Analyze network traffic on port 8080.\r\nFLAG format: PCA{...}"
            return "PCA{demo_simulation_flag_success}"
        elif root_cmd == "ifconfig" or root_cmd == "ip":
            return f"eth0: inet {self.vm.ip_address or '10.200.0.15'} netmask 255.255.255.0 broadcast 10.200.0.255"
        elif root_cmd == "help":
            return "Available built-in commands: whoami, id, uname, hostname, ls, pwd, cat, ip, clear, exit"
        elif root_cmd == "clear":
            return "\x1b[2J\x1b[H"
        elif root_cmd == "exit":
            self.is_active = False
            return "Logout: Connection closed."
        else:
            return f"bash: {root_cmd}: command not found (Simulation environment)"

    async def _run_real_ssh_terminal(self):
        """Connects to real VM IP through SSH Gateway using Paramiko non-blocking channel."""
        import paramiko

        ssh_user = self.vm.ssh_user or "student"
        ssh_host = self.vm.ip_address
        ssh_port = self.vm.ssh_port or 22

        # Strict destination validation (SSRF & proxy abuse prevention)
        validate_ssh_destination(ssh_host, ssh_port)

        if settings.SERVICE_ROLE != "ssh_gateway":
            raise PermissionError(
                "Xavfsizlik buzilishi: SSH xususiy kalitini faqat ajratilgan 'ssh_gateway' servisi o'qishi mumkin."
            )

        if not settings.SSH_GATEWAY_PRIVATE_KEY_PATH:
            raise RuntimeError(
                "Haqiqiy SSH ulanish uchun SSH_GATEWAY_PRIVATE_KEY_PATH sozlanmagan. "
                "Real SSH integratsiyasi hali faollashtirilmagan."
            )

        client = paramiko.SSHClient()
        # Ephemeral lab VMs use host keys provisioned per lab; RejectPolicy/known_hosts can be layered in production
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self._ssh_client = client

        loop = asyncio.get_running_loop()

        def _connect():
            pkey = paramiko.RSAKey.from_private_key_file(settings.SSH_GATEWAY_PRIVATE_KEY_PATH)
            client.connect(
                hostname=ssh_host,
                port=ssh_port,
                username=ssh_user,
                pkey=pkey,
                timeout=10.0,
                allow_agent=False,
                look_for_keys=False,
            )
            return client.invoke_shell(term="xterm-256color", width=80, height=24)

        try:
            channel = await loop.run_in_executor(None, _connect)
            channel.setblocking(False)
            self._channel = channel
        except Exception as e:
            await self.ws.send_text(f"\r\n\x1b[31m[SSH CONNECTION FAILED]: {str(e)}\x1b[0m\r\n")
            return

        async def _read_from_channel():
            while self.is_active:
                if channel.recv_ready():
                    data = channel.recv(4096)
                    if not data:
                        break
                    await self.ws.send_bytes(data)
                elif channel.exit_status_ready():
                    break
                await asyncio.sleep(0.02)

        async def _read_from_ws():
            while self.is_active:
                msg = await self.ws.receive()
                if msg.get("type") == "websocket.disconnect":
                    break
                text_data = msg.get("text")
                if text_data:
                    if text_data.startswith("{") and text_data.endswith("}"):
                        try:
                            ctrl = json.loads(text_data)
                            if ctrl.get("type") == "resize":
                                cols = int(ctrl.get("cols", 80))
                                rows = int(ctrl.get("rows", 24))
                                channel.resize_pty(width=cols, height=rows)
                                continue
                        except Exception:
                            pass
                    channel.send(text_data.encode("utf-8"))
                bytes_data = msg.get("bytes")
                if bytes_data:
                    channel.send(bytes_data)

        read_task = asyncio.create_task(_read_from_channel())
        write_task = asyncio.create_task(_read_from_ws())

        done, pending = await asyncio.wait(
            [read_task, write_task],
            return_when=asyncio.FIRST_COMPLETED
        )
        for t in pending:
            t.cancel()
