"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchAdminLabEngineHealthApi,
  fetchAdminLabWorkersApi,
  fetchAdminLabSessionsApi,
  adminSweepExpiredSessionsApi,
  terminateLabSessionApi,
  LabWorkerItem,
  LabEngineHealthItem,
  LabSessionItem,
} from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Server,
  Activity,
  Cpu,
  RefreshCw,
  Trash2,
  AlertCircle,
  CheckCircle2,
  Clock,
  Layers,
  Terminal,
  Shield,
  Zap,
} from "lucide-react";

export default function AdminLabWorkersPage() {
  const queryClient = useQueryClient();
  const { accessToken, user, isLoading: isAuthLoading } = useAuth();
  const [sweepResult, setSweepResult] = useState<string | null>(null);

  // 1. Fetch Engine Health
  const { data: health, isLoading: isHealthLoading } = useQuery<LabEngineHealthItem>({
    queryKey: ["admin-engine-health"],
    queryFn: () => (accessToken ? fetchAdminLabEngineHealthApi(accessToken) : Promise.reject()),
    enabled: !!accessToken,
    refetchInterval: 5000,
  });

  // 2. Fetch Workers
  const { data: workers, isLoading: isWorkersLoading } = useQuery<LabWorkerItem[]>({
    queryKey: ["admin-workers"],
    queryFn: () => (accessToken ? fetchAdminLabWorkersApi(accessToken) : Promise.reject()),
    enabled: !!accessToken,
    refetchInterval: 5000,
  });

  // 3. Fetch All Sessions
  const { data: sessions, isLoading: isSessionsLoading } = useQuery<LabSessionItem[]>({
    queryKey: ["admin-all-sessions"],
    queryFn: () => (accessToken ? fetchAdminLabSessionsApi(accessToken) : Promise.reject()),
    enabled: !!accessToken,
    refetchInterval: 5000,
  });

  // Sweep expired mutation
  const sweepMutation = useMutation({
    mutationFn: () => (accessToken ? adminSweepExpiredSessionsApi(accessToken) : Promise.reject()),
    onSuccess: (data) => {
      setSweepResult(data.message);
      queryClient.invalidateQueries({ queryKey: ["admin-all-sessions"] });
      queryClient.invalidateQueries({ queryKey: ["admin-engine-health"] });
    },
  });

  // Admin terminate mutation
  const terminateMutation = useMutation({
    mutationFn: (sessionId: string) =>
      accessToken ? terminateLabSessionApi(sessionId, accessToken) : Promise.reject(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-all-sessions"] });
      queryClient.invalidateQueries({ queryKey: ["admin-engine-health"] });
    },
  });

  if (isAuthLoading || isHealthLoading || isWorkersLoading) {
    return (
      <div className="flex justify-center items-center min-h-[60vh]">
        <LoadingSpinner />
      </div>
    );
  }

  const capacityPercent =
    health && health.total_capacity > 0
      ? Math.round((health.used_capacity / health.total_capacity) * 100)
      : 0;

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-8">
      {/* Page Title & Action */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-[#1E293B]">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-wide flex items-center gap-2">
            <Server className="w-6 h-6 text-[#00E5FF]" />
            Docker Lab Engine Monitoring
          </h1>
          <p className="text-xs text-gray-400 mt-1">
            Docker konteyner klasterlari, ishchi tugunlar (workers) va barcha faol laboratoriya sessiyalari monitoringi
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Button
            onClick={() => sweepMutation.mutate()}
            disabled={sweepMutation.isPending}
            variant="outline"
            className="border-[#1E293B] hover:border-orange-500/50 text-orange-400 text-xs gap-2"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${sweepMutation.isPending ? "animate-spin" : ""}`} />
            Muddati O'tganlarni Tozalash (Sweep)
          </Button>
        </div>
      </div>

      {sweepResult && (
        <div className="p-3 bg-green-950/40 border border-green-800 rounded-lg text-xs text-green-300 flex items-center justify-between">
          <span>{sweepResult}</span>
          <button onClick={() => setSweepResult(null)} className="text-gray-400 hover:text-white">
            ✕
          </button>
        </div>
      )}

      {/* Engine Status Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {/* Daemon Connection */}
        <Card className="bg-[#0F172A] border-[#1E293B]">
          <CardContent className="pt-6">
            <div className="flex items-center justify-between text-xs text-gray-400 mb-2">
              <span>Docker Daemon Holati</span>
              <Activity className="w-4 h-4 text-[#00E5FF]" />
            </div>
            <div className="flex items-center gap-2">
              {health?.execution_mode === "REAL_DOCKER" || health?.daemon_connected ? (
                <>
                  <CheckCircle2 className="w-5 h-5 text-[#22C55E]" />
                  <span className="text-base font-bold text-white">REAL DOCKER (Online)</span>
                </>
              ) : health?.execution_mode === "SIMULATION" ? (
                <>
                  <AlertCircle className="w-5 h-5 text-[#F59E0B]" />
                  <span className="text-base font-bold text-white">SIMULATION REJIMI</span>
                </>
              ) : (
                <>
                  <AlertCircle className="w-5 h-5 text-red-500" />
                  <span className="text-base font-bold text-white">DOCKER O'CHIQ</span>
                </>
              )}
            </div>
            <p className="text-[11px] text-gray-400 mt-2">
              {health?.daemon_connected
                ? `Versiya: ${health.docker_version || "noma'lum"}`
                : health?.execution_mode === "SIMULATION"
                ? "Host Docker daemon o'chiq. Xavfsiz simulyatsiya dvigateli faol."
                : "Docker infratuzilmasi mavjud emas. Simulyatsiya o'chirilgan."}
            </p>
          </CardContent>
        </Card>

        {/* Active Workers */}
        <Card className="bg-[#0F172A] border-[#1E293B]">
          <CardContent className="pt-6">
            <div className="flex items-center justify-between text-xs text-gray-400 mb-2">
              <span>Ishchi Tugunlar</span>
              <Server className="w-4 h-4 text-[#22C55E]" />
            </div>
            <div className="text-2xl font-bold font-mono text-white">
              {health?.active_workers_count || 0}
            </div>
            <p className="text-[11px] text-gray-400 mt-2">Klasterdagi faol Docker tugunlar</p>
          </CardContent>
        </Card>

        {/* Capacity / Load */}
        <Card className="bg-[#0F172A] border-[#1E293B]">
          <CardContent className="pt-6">
            <div className="flex items-center justify-between text-xs text-gray-400 mb-2">
              <span>Umumiy Sig'im</span>
              <Cpu className="w-4 h-4 text-[#00E5FF]" />
            </div>
            <div className="text-2xl font-bold font-mono text-white">
              {health?.used_capacity} / {health?.total_capacity}
            </div>
            <div className="w-full bg-[#1E293B] h-1.5 rounded-full mt-2 overflow-hidden">
              <div
                className="bg-[#00E5FF] h-full rounded-full transition-all"
                style={{ width: `${Math.min(capacityPercent, 100)}%` }}
              />
            </div>
            <p className="text-[10px] text-gray-400 mt-1 font-mono">{capacityPercent}% yuklangan</p>
          </CardContent>
        </Card>

        {/* Active Sessions */}
        <Card className="bg-[#0F172A] border-[#1E293B]">
          <CardContent className="pt-6">
            <div className="flex items-center justify-between text-xs text-gray-400 mb-2">
              <span>Faol Sessiyalar</span>
              <Terminal className="w-4 h-4 text-[#A855F7]" />
            </div>
            <div className="text-2xl font-bold font-mono text-[#A855F7]">
              {health?.active_sessions_count || 0}
            </div>
            <p className="text-[11px] text-gray-400 mt-2">Hozirda ishlayotgan laboratoriyalar</p>
          </CardContent>
        </Card>
      </div>

      {/* Workers List Table */}
      <Card className="bg-[#0F172A] border-[#1E293B]">
        <CardHeader className="pb-3 border-b border-[#1E293B]">
          <CardTitle className="text-base text-white flex items-center gap-2">
            <Layers className="w-4 h-4 text-[#00E5FF]" />
            Ishchi Tugunlar Klasteri (Docker Workers)
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#111827] text-gray-400 uppercase font-mono text-[10px] border-b border-[#1E293B]">
                <tr>
                  <th className="py-3 px-4">Tugun ID</th>
                  <th className="py-3 px-4">Hostname / IP</th>
                  <th className="py-3 px-4">Docker Versiyasi</th>
                  <th className="py-3 px-4">Holati</th>
                  <th className="py-3 px-4">Konkurrentlik</th>
                  <th className="py-3 px-4">Oxirgi Heartbeat</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E293B] text-gray-300 font-mono">
                {workers && workers.length > 0 ? (
                  workers.map((w) => (
                    <tr key={w.id} className="hover:bg-[#111827]/60 transition-colors">
                      <td className="py-3 px-4 font-bold text-white flex items-center gap-2">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            w.is_healthy ? "bg-[#22C55E]" : "bg-red-500"
                          }`}
                        />
                        {w.worker_id}
                      </td>
                      <td className="py-3 px-4">
                        {w.hostname} ({w.ip_address})
                      </td>
                      <td className="py-3 px-4 text-gray-400">{w.docker_version || "simulated"}</td>
                      <td className="py-3 px-4">
                        <Badge
                          className={
                            w.status === "active"
                              ? "bg-[#22C55E]/20 text-[#22C55E] border border-[#22C55E]/40"
                              : "bg-gray-800 text-gray-400"
                          }
                        >
                          {w.status.toUpperCase()}
                        </Badge>
                      </td>
                      <td className="py-3 px-4">
                        <span className="text-[#00E5FF]">{w.current_sessions_count}</span> /{" "}
                        {w.max_concurrent_sessions}
                      </td>
                      <td className="py-3 px-4 text-gray-400">
                        {new Date(w.last_heartbeat_at).toLocaleTimeString()}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="text-center py-6 text-gray-500">
                      Ro'yxatdan o'tgan ishchi tugunlar mavjud emas.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* All Platform Sessions Table */}
      <Card className="bg-[#0F172A] border-[#1E293B]">
        <CardHeader className="pb-3 border-b border-[#1E293B]">
          <CardTitle className="text-base text-white flex items-center gap-2">
            <Terminal className="w-4 h-4 text-[#00E5FF]" />
            Barcha Talabalar Sessiyalari (All Lab Sessions)
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#111827] text-gray-400 uppercase font-mono text-[10px] border-b border-[#1E293B]">
                <tr>
                  <th className="py-3 px-4">Sessiya ID</th>
                  <th className="py-3 px-4">Laboratoriya</th>
                  <th className="py-3 px-4">Holati</th>
                  <th className="py-3 px-4">Port / IP</th>
                  <th className="py-3 px-4">Qolgan Vaqt</th>
                  <th className="py-3 px-4 text-right">Amallar</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E293B] text-gray-300 font-mono">
                {sessions && sessions.length > 0 ? (
                  sessions.map((s) => (
                    <tr key={s.id} className="hover:bg-[#111827]/60 transition-colors">
                      <td className="py-3 px-4 text-gray-400">{s.id.slice(0, 8)}...</td>
                      <td className="py-3 px-4 text-white font-medium">{s.lab_title || s.lab_slug}</td>
                      <td className="py-3 px-4">
                        <Badge
                          className={
                            s.status === "running"
                              ? "bg-[#22C55E]/20 text-[#22C55E] border border-[#22C55E]/40"
                              : s.status === "stopped"
                              ? "bg-orange-950/40 text-orange-400 border border-orange-800"
                              : s.status === "terminated"
                              ? "bg-gray-800 text-gray-400"
                              : "bg-yellow-950/40 text-yellow-400"
                          }
                        >
                          {s.status.toUpperCase()}
                        </Badge>
                      </td>
                      <td className="py-3 px-4">
                        {s.port ? `${s.ip_address}:${s.port}` : "—"}
                      </td>
                      <td className="py-3 px-4 text-gray-400">
                        {s.time_remaining_seconds > 0
                          ? `${Math.floor(s.time_remaining_seconds / 60)} daqiqa`
                          : "Muddati tugagan"}
                      </td>
                      <td className="py-3 px-4 text-right">
                        {s.status !== "terminated" && (
                          <Button
                            variant="destructive"
                            size="sm"
                            onClick={() => terminateMutation.mutate(s.id)}
                            disabled={terminateMutation.isPending}
                            className="text-[10px] h-7 px-2"
                          >
                            <Trash2 className="w-3 h-3 mr-1" /> Majburiy To'xtatish
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="text-center py-6 text-gray-500">
                      Sessiyalar mavjud emas.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
