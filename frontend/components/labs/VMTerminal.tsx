"use client";

import React, { useEffect, useRef, useState, useCallback } from "react";
import { Terminal } from "@xterm/xterm";
import "@xterm/xterm/css/xterm.css";
import { API_BASE_URL, VMItem } from "@/lib/api";
import {
  Play,
  Square,
  RotateCw,
  Trash2,
  Terminal as TerminalIcon,
  AlertCircle,
  Clock,
  Shield,
  Cpu,
  HardDrive,
} from "lucide-react";

interface VMTerminalProps {
  vm: VMItem;
  accessToken?: string | null;
  onRefresh?: () => void;
  onAction?: (action: "start" | "stop" | "restart" | "terminate") => Promise<void>;
}

export const VMTerminal: React.FC<VMTerminalProps> = ({
  vm,
  accessToken,
  onRefresh,
  onAction,
}) => {
  const terminalRef = useRef<HTMLDivElement>(null);
  const termInstance = useRef<Terminal | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const [connStatus, setConnStatus] = useState<
    "DISCONNECTED" | "CONNECTING" | "CONNECTED" | "ERROR"
  >("DISCONNECTED");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [loadingAction, setLoadingAction] = useState<string | null>(null);

  const connectTerminal = useCallback(async () => {
    if (vm.status !== "running" || !accessToken) return;
    setConnStatus("CONNECTING");
    setErrorMessage(null);

    try {
      // 1. Request one-time ticket from backend (never exposed in WS query string)
      const ticketRes = await fetch(`${API_BASE_URL}/api/v1/vms/${vm.id}/ticket`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${accessToken}`,
        },
      });

      if (!ticketRes.ok) {
        const err = await ticketRes.json();
        throw new Error(err.detail || "Failed to obtain WebSocket connection ticket");
      }

      const ticketData = await ticketRes.json();
      const wsBase =
        process.env.NEXT_PUBLIC_SSH_GATEWAY_WS_URL ||
        API_BASE_URL.replace(/^http/, "ws");
      const wsUrl = `${wsBase}${ticketData.websocket_url}`;

      // 2. Open WebSocket without credentials in URL
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        // Send short-lived ticket in first auth frame (never in query string)
        ws.send(JSON.stringify({ type: "auth", ticket: ticketData.ticket }));
        setConnStatus("CONNECTED");
        if (termInstance.current) {
          termInstance.current.focus();
        }
      };

      ws.onmessage = (event) => {
        if (termInstance.current) {
          termInstance.current.write(event.data);
        }
      };

      ws.onerror = () => {
        setConnStatus("ERROR");
        setErrorMessage("WebSocket xavfsiz kanal xatoligi yuz berdi.");
      };

      ws.onclose = () => {
        setConnStatus("DISCONNECTED");
      };
    } catch (e: any) {
      setConnStatus("ERROR");
      setErrorMessage(e.message || "VM terminaliga ulanib bo'lmadi.");
    }
  }, [vm.id, vm.status, accessToken]);

  useEffect(() => {
    if (!terminalRef.current) return;

    const term = new Terminal({
      cursorBlink: true,
      fontFamily: 'Consolas, Monaco, "Courier New", monospace',
      fontSize: 14,
      theme: {
        background: "#0d1117",
        foreground: "#c9d1d9",
        cursor: "#58a6ff",
        selectionBackground: "#1f6feb",
      },
      convertEol: true,
    });

    term.open(terminalRef.current);
    termInstance.current = term;

    term.onData((data) => {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(data);
      }
    });

    const handleResize = () => {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(
          JSON.stringify({ type: "resize", cols: term.cols, rows: term.rows })
        );
      }
    };
    window.addEventListener("resize", handleResize);

    if (vm.status === "running") {
      connectTerminal();
    }

    return () => {
      window.removeEventListener("resize", handleResize);
      if (wsRef.current) {
        wsRef.current.close();
      }
      term.dispose();
    };
  }, [vm.status, connectTerminal]);

  const handleActionClick = async (
    action: "start" | "stop" | "restart" | "terminate"
  ) => {
    if (!onAction) return;
    setLoadingAction(action);
    setErrorMessage(null);
    try {
      await onAction(action);
      if (onRefresh) onRefresh();
    } catch (e: any) {
      setErrorMessage(e.message || `Action ${action} failed`);
    } finally {
      setLoadingAction(null);
    }
  };

  const getStatusBadgeColor = (status: string) => {
    switch (status.toLowerCase()) {
      case "running":
        return "bg-green-500/10 text-green-400 border-green-500/20";
      case "stopped":
        return "bg-yellow-500/10 text-yellow-400 border-yellow-500/20";
      case "provisioning":
      case "starting":
        return "bg-blue-500/10 text-blue-400 border-blue-500/20";
      case "failed":
        return "bg-red-500/10 text-red-400 border-red-500/20";
      default:
        return "bg-gray-500/10 text-gray-400 border-gray-500/20";
    }
  };

  const isExpired = new Date(vm.expires_at).getTime() <= Date.now();

  return (
    <div className="flex flex-col h-full bg-[#0d1117] rounded-xl border border-gray-800 overflow-hidden shadow-2xl">
      {/* Top Header Bar */}
      <div className="flex flex-wrap items-center justify-between px-4 py-3 bg-[#161b22] border-b border-gray-800 gap-3">
        <div className="flex items-center space-x-3">
          <TerminalIcon className="w-5 h-5 text-indigo-400" />
          <span className="font-semibold text-gray-200 text-sm">{vm.vm_name}</span>

          <span
            className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${getStatusBadgeColor(
              vm.status
            )}`}
          >
            {vm.status.toUpperCase()}
          </span>

          {vm.is_simulated ? (
            <span className="px-2 py-0.5 rounded text-xs font-mono bg-purple-500/10 text-purple-400 border border-purple-500/20">
              SIMULATION MODE (NO REAL VM)
            </span>
          ) : (
            <span className="px-2 py-0.5 rounded text-xs font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1">
              <Shield className="w-3 h-3" /> REAL VM
            </span>
          )}
        </div>

        {/* Center: Specs (never show fake IP as real) */}
        <div className="hidden md:flex items-center space-x-4 text-xs text-gray-400">
          <span className="flex items-center gap-1">
            <Cpu className="w-3.5 h-3.5 text-blue-400" /> {vm.cpu_cores} vCPU
          </span>
          <span className="flex items-center gap-1">
            <HardDrive className="w-3.5 h-3.5 text-amber-400" /> {vm.memory_mb} MB RAM
          </span>
          {vm.is_simulated ? (
            <span className="font-mono text-purple-300">
              IP: Simulated ({vm.ip_address || "virtual"})
            </span>
          ) : vm.ip_address ? (
            <span className="font-mono text-gray-300">IP: {vm.ip_address}</span>
          ) : null}
        </div>

        {/* Right: Controls */}
        <div className="flex items-center space-x-2">
          {vm.status === "stopped" && (
            <button
              onClick={() => handleActionClick("start")}
              disabled={loadingAction !== null}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-green-600/20 hover:bg-green-600/30 text-green-400 text-xs font-medium rounded-lg border border-green-600/30 transition-colors"
            >
              <Play className="w-3.5 h-3.5" /> Start
            </button>
          )}

          {vm.status === "running" && (
            <>
              <button
                onClick={() => handleActionClick("restart")}
                disabled={loadingAction !== null}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-blue-600/20 hover:bg-blue-600/30 text-blue-400 text-xs font-medium rounded-lg border border-blue-600/30 transition-colors"
              >
                <RotateCw className="w-3.5 h-3.5" /> Reboot
              </button>
              <button
                onClick={() => handleActionClick("stop")}
                disabled={loadingAction !== null}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-yellow-600/20 hover:bg-yellow-600/30 text-yellow-400 text-xs font-medium rounded-lg border border-yellow-600/30 transition-colors"
              >
                <Square className="w-3.5 h-3.5" /> Stop
              </button>
            </>
          )}

          {vm.status !== "terminated" && (
            <button
              onClick={() => handleActionClick("terminate")}
              disabled={loadingAction !== null}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-red-600/20 hover:bg-red-600/30 text-red-400 text-xs font-medium rounded-lg border border-red-600/30 transition-colors"
            >
              <Trash2 className="w-3.5 h-3.5" /> Destroy
            </button>
          )}
        </div>
      </div>

      {/* Error notification bar */}
      {errorMessage && (
        <div className="flex items-center gap-2 px-4 py-2 bg-red-950/50 border-b border-red-800/40 text-red-300 text-xs">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Terminal View Container */}
      <div className="relative flex-1 p-2 bg-[#0d1117] min-h-[420px]">
        {vm.status !== "running" || isExpired ? (
          <div className="absolute inset-0 flex flex-col items-center justify-center bg-[#0d1117]/95 z-10 text-gray-400">
            <TerminalIcon className="w-12 h-12 mb-3 text-gray-600" />
            <p className="text-sm font-medium">
              {isExpired
                ? "VM Sessiya Muddati Tugagan (EXPIRED)"
                : `Virtual Machine is ${vm.status.toUpperCase()}`}
            </p>
            <p className="text-xs text-gray-500 mt-1">
              Terminalga ulanish uchun VM RUNNING holatida bo'lishi shart.
            </p>
          </div>
        ) : connStatus === "CONNECTING" ? (
          <div className="absolute inset-0 flex flex-col items-center justify-center bg-[#0d1117]/80 z-10 text-gray-400">
            <RotateCw className="w-8 h-8 animate-spin mb-3 text-indigo-400" />
            <p className="text-sm">
              {vm.is_simulated
                ? "Simulyatsiya terminaliga ulanilmoqda..."
                : "Xavfsiz SSH Gateway ga ulanilmoqda..."}
            </p>
          </div>
        ) : null}

        <div ref={terminalRef} className="w-full h-full" />
      </div>

      {/* Bottom Status Footer */}
      <div className="flex items-center justify-between px-4 py-2 bg-[#161b22] border-t border-gray-800 text-xs text-gray-400">
        <div className="flex items-center gap-2">
          <span
            className={`w-2 h-2 rounded-full ${
              connStatus === "CONNECTED"
                ? "bg-green-400 animate-pulse"
                : connStatus === "CONNECTING"
                ? "bg-amber-400"
                : "bg-red-400"
            }`}
          />
          <span>
            {vm.is_simulated ? "Simulated Shell" : "SSH Gateway"}: {connStatus}
          </span>
        </div>

        <div className="flex items-center gap-3">
          <span className="flex items-center gap-1 font-mono">
            <Clock className="w-3.5 h-3.5 text-gray-400" />
            Session expires: {new Date(vm.expires_at).toLocaleTimeString()}
          </span>
        </div>
      </div>
    </div>
  );
};

export default VMTerminal;
