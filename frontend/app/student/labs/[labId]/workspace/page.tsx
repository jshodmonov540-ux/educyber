"use client";

import React, { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchLabDetail,
  fetchActiveLabSessionApi,
  startLabSessionApi,
  stopLabSessionApi,
  restartLabSessionApi,
  terminateLabSessionApi,
  extendLabSessionApi,
  verifyLabSessionFlagApi,
  fetchLabSessionEventsApi,
  startLabVMApi,
  fetchVMDetailApi,
  performVMActionApi,
  LabSessionItem,
  LabDetailItem,
  VMItem,
} from "@/lib/api";
import dynamic from "next/dynamic";

const VMTerminal = dynamic(() => import("@/components/labs/VMTerminal"), {
  ssr: false,
});
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Terminal,
  Play,
  Square,
  RotateCcw,
  Trash2,
  Clock,
  Cpu,
  HardDrive,
  ExternalLink,
  ShieldAlert,
  ShieldCheck,
  Flag,
  Activity,
  History,
  AlertTriangle,
  ArrowLeft,
  ChevronDown,
  ChevronUp,
} from "lucide-react";

export default function StudentLabWorkspacePage() {
  const params = useParams();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { accessToken, isLoading: isAuthLoading } = useAuth();
  const labId = params.labId as string;

  const [selectedTaskIndex, setSelectedTaskIndex] = useState<number>(0);
  const [flagInput, setFlagInput] = useState<string>("");
  const [flagFeedback, setFlagFeedback] = useState<{
    correct?: boolean;
    message?: string;
    points?: number;
  } | null>(null);
  const [showLogs, setShowLogs] = useState<boolean>(false);
  const [timeRemaining, setTimeRemaining] = useState<number>(0);
  const [activeVm, setActiveVm] = useState<VMItem | null>(null);
  const [vmLoading, setVmLoading] = useState<boolean>(false);
  const [vmError, setVmError] = useState<string | null>(null);

  // 1. Fetch Lab Detail
  const { data: lab, isLoading: isLabLoading } = useQuery<LabDetailItem>({
    queryKey: ["lab-detail", labId],
    queryFn: () => fetchLabDetail(labId, accessToken || undefined),
    enabled: !!labId,
  });

  const isVmLab = lab?.lab_type === "vm";

  // 2. Fetch Active Session with live polling (for Docker labs)
  const {
    data: session,
    isLoading: isSessionLoading,
    refetch: refetchSession,
  } = useQuery<LabSessionItem | null>({
    queryKey: ["active-lab-session", labId],
    queryFn: () => fetchActiveLabSessionApi(labId, accessToken || undefined),
    enabled: !!labId && !!accessToken && !isVmLab,
    refetchInterval: (query) => {
      const s = query.state.data;
      if (!s) return 5000;
      if (s.status === "running" || s.status === "provisioning" || s.status === "starting") {
        return 3000;
      }
      return 10000;
    },
  });

  const handleStartVm = async () => {
    setVmLoading(true);
    setVmError(null);
    try {
      const vm = await startLabVMApi(labId, "small", accessToken);
      setActiveVm(vm);
    } catch (e: any) {
      setVmError(e.message || "VM ishga tushirib bo'lmadi");
    } finally {
      setVmLoading(false);
    }
  };

  const handleRefreshVm = async () => {
    if (!activeVm) return;
    try {
      const updated = await fetchVMDetailApi(activeVm.id, accessToken);
      setActiveVm(updated);
    } catch (e: any) {
      setVmError(e.message);
    }
  };

  const handleVmAction = async (action: "start" | "stop" | "restart" | "terminate") => {
    if (!activeVm) return;
    await performVMActionApi(activeVm.id, action, accessToken);
    await handleRefreshVm();
  };

  // 3. Fetch Event Logs
  const { data: events } = useQuery({
    queryKey: ["lab-session-events", session?.id],
    queryFn: () => (session ? fetchLabSessionEventsApi(session.id, accessToken || undefined) : Promise.resolve([])),
    enabled: !!session?.id && showLogs,
    refetchInterval: showLogs ? 4000 : false,
  });

  // Countdown timer calculation
  useEffect(() => {
    if (!session?.expires_at) return;
    const updateCountdown = () => {
      const now = new Date().getTime();
      const exp = new Date(session.expires_at).getTime();
      const diff = Math.max(0, Math.floor((exp - now) / 1000));
      setTimeRemaining(diff);
    };
    updateCountdown();
    const interval = setInterval(updateCountdown, 1000);
    return () => clearInterval(interval);
  }, [session?.expires_at]);

  const formatCountdown = (totalSeconds: number) => {
    const hours = Math.floor(totalSeconds / 3600);
    const mins = Math.floor((totalSeconds % 3600) / 60);
    const secs = totalSeconds % 60;
    return `${hours.toString().padStart(2, "0")}:${mins
      .toString()
      .padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  // Mutations
  const startMutation = useMutation({
    mutationFn: () => startLabSessionApi(labId, undefined, accessToken),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["active-lab-session", labId] });
    },
  });

  const stopMutation = useMutation({
    mutationFn: () => (session ? stopLabSessionApi(session.id, accessToken) : Promise.reject()),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["active-lab-session", labId] });
    },
  });

  const restartMutation = useMutation({
    mutationFn: () => (session ? restartLabSessionApi(session.id, accessToken) : Promise.reject()),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["active-lab-session", labId] });
    },
  });

  const terminateMutation = useMutation({
    mutationFn: () => (session ? terminateLabSessionApi(session.id, accessToken) : Promise.reject()),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["active-lab-session", labId] });
    },
  });

  const extendMutation = useMutation({
    mutationFn: () => (session ? extendLabSessionApi(session.id, 30, accessToken) : Promise.reject()),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["active-lab-session", labId] });
    },
  });

  const flagMutation = useMutation({
    mutationFn: (payload: { taskId: string; flag: string }) =>
      session
        ? verifyLabSessionFlagApi(session.id, payload.taskId, payload.flag, accessToken)
        : Promise.reject(),
    onSuccess: (data) => {
      setFlagFeedback(data);
      if (data.correct) setFlagInput("");
      queryClient.invalidateQueries({ queryKey: ["lab-session-events", session?.id] });
    },
    onError: (err: any) => {
      setFlagFeedback({ correct: false, message: err.message || "Xatolik yuz berdi" });
    },
  });

  if (isAuthLoading || isLabLoading || isSessionLoading) {
    return (
      <div className="flex justify-center items-center min-h-[60vh]">
        <LoadingSpinner />
      </div>
    );
  }

  if (!lab) {
    return (
      <div className="text-center py-20">
        <h2 className="text-xl text-red-400 font-semibold">Laboratoriya topilmadi</h2>
        <Button onClick={() => router.push("/labs")} className="mt-4">
          Katalogga qaytish
        </Button>
      </div>
    );
  }

  const tasks = lab.config?.tasks || [];
  const currentTask = tasks[selectedTaskIndex];
  const isRunning = session?.status === "running";
  const isStopped = session?.status === "stopped";
  const isProvisioning = session?.status === "provisioning" || session?.status === "starting";

  const getStatusBadge = (status?: string) => {
    switch (status) {
      case "running":
        return (
          <Badge className="bg-[#22C55E]/20 text-[#22C55E] border border-[#22C55E]/40 px-3 py-1 flex items-center gap-1.5 font-mono text-xs">
            <span className="w-2 h-2 rounded-full bg-[#22C55E] animate-ping" />
            ISHLAMOQDA (RUNNING)
          </Badge>
        );
      case "provisioning":
      case "starting":
        return (
          <Badge className="bg-[#EAB308]/20 text-[#EAB308] border border-[#EAB308]/40 px-3 py-1 flex items-center gap-1.5 font-mono text-xs">
            <LoadingSpinner className="w-3 h-3 text-[#EAB308]" />
            ISHLANMOQDA ({status.toUpperCase()})
          </Badge>
        );
      case "stopped":
        return (
          <Badge className="bg-[#F97316]/20 text-[#F97316] border border-[#F97316]/40 px-3 py-1 font-mono text-xs">
            TO'XTATILGAN (STOPPED)
          </Badge>
        );
      case "terminated":
        return (
          <Badge className="bg-gray-800 text-gray-400 border border-gray-700 px-3 py-1 font-mono text-xs">
            YAKUNLANGAN (TERMINATED)
          </Badge>
        );
      case "failed":
        return (
          <Badge className="bg-red-900/30 text-red-400 border border-red-800 px-3 py-1 font-mono text-xs">
            XATOLIK (FAILED)
          </Badge>
        );
      default:
        return (
          <Badge className="bg-gray-800 text-gray-400 border border-gray-700 px-3 py-1 font-mono text-xs">
            KUTILMOQDA (PENDING)
          </Badge>
        );
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      {/* Header bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-[#1E293B]">
        <div className="flex items-center gap-3">
          <Link
            href="/labs"
            className="p-2 rounded-lg bg-[#0F172A] border border-[#1E293B] hover:border-[#00E5FF]/40 text-gray-400 hover:text-white transition-all"
          >
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl font-bold text-white tracking-wide">{lab.title}</h1>
              <Badge variant="cyan" className="font-mono text-xs uppercase">
                {lab.lab_type}
              </Badge>
            </div>
            <p className="text-xs text-gray-400 mt-1">{lab.description}</p>
          </div>
        </div>

        {/* Live Status and Countdown Timer */}
        <div className="flex items-center gap-4">
          {session?.execution_mode && (
            <Badge
              className={`font-mono text-xs px-2.5 py-1 border ${
                session.execution_mode === "REAL_DOCKER"
                  ? "bg-emerald-950/80 text-emerald-300 border-emerald-500/40"
                  : "bg-amber-950/80 text-amber-300 border-amber-500/40"
              }`}
            >
              {session.execution_mode === "REAL_DOCKER" ? "REAL DOCKER" : "SIMULATION"}
            </Badge>
          )}
          {session && (
            <div className="flex items-center gap-2 bg-[#0F172A] border border-[#1E293B] px-3 py-1.5 rounded-lg">
              <Clock className="w-4 h-4 text-[#00E5FF]" />
              <div className="flex flex-col">
                <span className="text-[10px] text-gray-400 uppercase font-mono">Qolgan vaqt</span>
                <span className="text-sm font-bold font-mono text-white">
                  {formatCountdown(timeRemaining)}
                </span>
              </div>
            </div>
          )}
          {getStatusBadge(session?.status)}
        </div>
      </div>

      {/* Main Grid: Workspace Control + Tasks & Flags */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Cols: Interactive Container Controls & Workspace OR VM Terminal */}
        <div className="lg:col-span-2 space-y-6">
          {isVmLab ? (
            <div className="space-y-4">
              {!activeVm || activeVm.status === "terminated" ? (
                <Card className="bg-[#0F172A] border-[#1E293B]">
                  <CardHeader>
                    <CardTitle className="text-base text-white flex items-center gap-2">
                      <Terminal className="w-4 h-4 text-[#00E5FF]" />
                      Virtual Machine (VM) Laboratoriyasi
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <p className="text-xs text-gray-400">
                      Ushbu laboratoriya izolyatsiyalangan virtual mashina va xavfsiz brauzer terminali orqali ishlaydi.
                    </p>
                    {vmError && (
                      <div className="p-3 bg-red-950/40 border border-red-800 rounded-lg text-xs text-red-300">
                        {vmError}
                      </div>
                    )}
                    <Button
                      onClick={handleStartVm}
                      disabled={vmLoading}
                      className="bg-[#00E5FF] hover:bg-[#00E5FF]/80 text-black font-semibold gap-2"
                    >
                      <Play className="w-4 h-4" />
                      {vmLoading ? "VM tayyorlanmoqda..." : "Virtual Mashinani Ishga Tushirish"}
                    </Button>
                  </CardContent>
                </Card>
              ) : (
                <VMTerminal
                  vm={activeVm}
                  accessToken={accessToken}
                  onRefresh={handleRefreshVm}
                  onAction={handleVmAction}
                />
              )}
            </div>
          ) : (
            <>
              {/* Container Controls Panel */}
          <Card className="bg-[#0F172A] border-[#1E293B]">
            <CardHeader className="flex flex-row items-center justify-between pb-3">
              <CardTitle className="text-base text-white flex items-center gap-2">
                <Terminal className="w-4 h-4 text-[#00E5FF]" />
                Docker Boshqaruv Paneli
              </CardTitle>
              {session?.worker_id && (
                <span className="text-xs text-gray-400 font-mono">
                  Tugun: <span className="text-[#00E5FF]">{session.worker_id}</span>
                </span>
              )}
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Action Buttons */}
              <div className="flex flex-wrap items-center gap-3">
                {!session || session.status === "terminated" || session.status === "failed" ? (
                  <Button
                    onClick={() => startMutation.mutate()}
                    disabled={startMutation.isPending}
                    className="bg-[#00E5FF] hover:bg-[#00E5FF]/80 text-black font-semibold gap-2"
                  >
                    <Play className="w-4 h-4" /> Laboratoriyani Ishga Tushirish
                  </Button>
                ) : null}

                {isRunning && (
                  <>
                    {session.access_url && (
                      <a
                        href={session.access_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#22C55E] hover:bg-[#22C55E]/80 text-black font-semibold text-sm transition-all"
                      >
                        <ExternalLink className="w-4 h-4" /> Veb-Interfeysni Ochish
                      </a>
                    )}

                    <Button
                      variant="outline"
                      onClick={() => stopMutation.mutate()}
                      disabled={stopMutation.isPending}
                      className="border-[#1E293B] hover:border-orange-500/50 text-orange-400 gap-1.5"
                    >
                      <Square className="w-4 h-4" /> To'xtatish
                    </Button>

                    <Button
                      variant="outline"
                      onClick={() => extendMutation.mutate()}
                      disabled={extendMutation.isPending}
                      className="border-[#1E293B] hover:border-[#00E5FF]/50 text-gray-300 gap-1.5"
                    >
                      <Clock className="w-4 h-4 text-[#00E5FF]" /> +30 Daqiqa
                    </Button>
                  </>
                )}

                {isStopped && (
                  <Button
                    onClick={() => restartMutation.mutate()}
                    disabled={restartMutation.isPending}
                    className="bg-[#22C55E] hover:bg-[#22C55E]/80 text-black font-semibold gap-2"
                  >
                    <RotateCcw className="w-4 h-4" /> Qayta Ishga Tushirish
                  </Button>
                )}

                {session && session.status !== "terminated" && (
                  <Button
                    variant="destructive"
                    onClick={() => terminateMutation.mutate()}
                    disabled={terminateMutation.isPending}
                    className="gap-1.5 ml-auto text-xs"
                  >
                    <Trash2 className="w-4 h-4" /> Yakunlash
                  </Button>
                )}
              </div>

              {/* Resource Metrics Cards (When running) */}
              {session && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-[#1E293B]">
                  <div className="bg-[#111827] p-3 rounded-lg border border-[#1E293B]">
                    <div className="flex items-center gap-2 text-xs text-gray-400">
                      <Cpu className="w-3.5 h-3.5 text-[#00E5FF]" /> CPU
                    </div>
                    <div className="text-lg font-mono font-bold text-white mt-1">
                      {session.cpu_usage_percent !== null && session.cpu_usage_percent !== undefined
                        ? `${session.cpu_usage_percent}%`
                        : "0.0%"}
                    </div>
                  </div>

                  <div className="bg-[#111827] p-3 rounded-lg border border-[#1E293B]">
                    <div className="flex items-center gap-2 text-xs text-gray-400">
                      <HardDrive className="w-3.5 h-3.5 text-[#22C55E]" /> Xotira
                    </div>
                    <div className="text-lg font-mono font-bold text-white mt-1">
                      {session.memory_usage_mb ? `${session.memory_usage_mb} MB` : "0 MB"}
                    </div>
                  </div>

                  <div className="bg-[#111827] p-3 rounded-lg border border-[#1E293B]">
                    <div className="text-xs text-gray-400">Host Port</div>
                    <div className="text-lg font-mono font-bold text-[#00E5FF] mt-1">
                      {session.port || "—"}
                    </div>
                  </div>

                  <div className="bg-[#111827] p-3 rounded-lg border border-[#1E293B]">
                    <div className="text-xs text-gray-400">IP Manzil</div>
                    <div className="text-sm font-mono font-semibold text-white mt-1.5 truncate">
                      {session.ip_address || "127.0.0.1"}
                    </div>
                  </div>
                </div>
              )}

              {/* Connection Instructions Card */}
              {isRunning && session.connection_details && (
                <div className="bg-[#111827] p-4 rounded-lg border border-[#1E293B] space-y-2">
                  <h4 className="text-xs font-semibold text-gray-300 uppercase tracking-wider">
                    Ulanish Ma'lumotlari:
                  </h4>
                  <p className="text-xs text-gray-400">
                    Konteyner ichki porti:{" "}
                    <span className="font-mono text-[#00E5FF]">
                      {session.connection_details.container_internal_port || 80}
                    </span>{" "}
                    | Ajratilgan ko'prik tarmog'i:{" "}
                    <span className="font-mono text-gray-300">
                      {session.connection_details.network_name}
                    </span>
                  </p>
                  <div className="bg-black/60 p-2.5 rounded font-mono text-xs text-gray-300 flex items-center justify-between">
                    <span>
                      curl http://{session.ip_address}:{session.port}
                    </span>
                  </div>
                </div>
              )}

              {/* Failure Alert */}
              {session?.status === "failed" && (
                <div className="p-3 bg-red-950/40 border border-red-800 rounded-lg text-xs text-red-300 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-red-400" />
                  <span>Xatolik: {session.failure_reason || "Konteynerni ishga tushirib bo'lmadi"}</span>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Audit Event Timeline (Collapsible) */}
          <Card className="bg-[#0F172A] border-[#1E293B]">
            <CardHeader
              className="flex flex-row items-center justify-between py-3 cursor-pointer select-none"
              onClick={() => setShowLogs(!showLogs)}
            >
              <CardTitle className="text-sm text-gray-300 flex items-center gap-2">
                <History className="w-4 h-4 text-[#00E5FF]" />
                Sessiya Hodisalari Jurnali (Audit Events)
              </CardTitle>
              {showLogs ? <ChevronUp className="w-4 h-4 text-gray-400" /> : <ChevronDown className="w-4 h-4 text-gray-400" />}
            </CardHeader>
            {showLogs && (
              <CardContent className="space-y-2 pt-0">
                {events && events.length > 0 ? (
                  <div className="space-y-2 max-h-60 overflow-y-auto font-mono text-xs">
                    {events.map((e) => (
                      <div
                        key={e.id}
                        className="p-2 bg-[#111827] rounded border border-[#1E293B] flex items-start justify-between"
                      >
                        <div>
                          <span className="text-[#00E5FF] font-semibold">{e.event_type}</span>:{" "}
                          <span className="text-gray-300">{e.message || "—"}</span>
                        </div>
                        <span className="text-[10px] text-gray-500 whitespace-nowrap ml-4">
                          {new Date(e.created_at).toLocaleTimeString()}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-gray-500 py-2">Hodisalar mavjud emas.</p>
                )}
              </CardContent>
            )}
          </Card>
            </>
          )}
        </div>

        {/* Right 1 Col: Tasks & Flag Submission */}
        <div className="space-y-6">
          <Card className="bg-[#0F172A] border-[#1E293B]">
            <CardHeader className="pb-3 border-b border-[#1E293B]">
              <CardTitle className="text-base text-white flex items-center gap-2">
                <Flag className="w-4 h-4 text-[#00E5FF]" />
                Topshiriqlar va Bayroqlar
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 pt-4">
              {tasks.length > 0 ? (
                <>
                  {/* Task Tabs */}
                  <div className="flex gap-2 border-b border-[#1E293B] pb-2 overflow-x-auto">
                    {tasks.map((t: any, idx: number) => (
                      <button
                        key={t.id}
                        onClick={() => {
                          setSelectedTaskIndex(idx);
                          setFlagFeedback(null);
                        }}
                        className={`px-3 py-1.5 rounded text-xs font-semibold whitespace-nowrap transition-all ${
                          selectedTaskIndex === idx
                            ? "bg-[#00E5FF] text-black"
                            : "bg-[#111827] text-gray-400 hover:text-white"
                        }`}
                      >
                        Topshiriq #{idx + 1}
                      </button>
                    ))}
                  </div>

                  {/* Active Task Details */}
                  {currentTask && (
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <h4 className="text-sm font-semibold text-white">{currentTask.title}</h4>
                        <span className="text-xs font-mono text-[#22C55E] font-bold">
                          +{currentTask.points || 10} XP
                        </span>
                      </div>
                      <p className="text-xs text-gray-400 leading-relaxed">
                        {currentTask.description}
                      </p>

                      {/* Hints */}
                      {currentTask.hints && currentTask.hints.length > 0 && (
                        <div className="p-3 bg-[#111827] rounded border border-[#1E293B] space-y-1">
                          <span className="text-[10px] text-gray-400 uppercase font-bold">Yordam (Hint):</span>
                          {currentTask.hints.map((h: any, hIdx: number) => (
                            <p key={hIdx} className="text-xs text-yellow-300/80">
                              💡 {h.content || h}
                            </p>
                          ))}
                        </div>
                      )}

                      {/* Flag Submission Input */}
                      <div className="pt-2 space-y-2">
                        <label className="text-xs font-medium text-gray-300">
                          Bayroqni kiriting (Flag submission):
                        </label>
                        <div className="flex gap-2">
                          <input
                            type="text"
                            value={flagInput}
                            onChange={(e) => setFlagInput(e.target.value)}
                            placeholder="FLAG{...}"
                            disabled={!session || session.status !== "running"}
                            className="flex-1 bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-[#00E5FF]"
                          />
                          <Button
                            onClick={() =>
                              flagMutation.mutate({
                                taskId: currentTask.id,
                                flag: flagInput,
                              })
                            }
                            disabled={
                              !flagInput.trim() ||
                              flagMutation.isPending ||
                              !session ||
                              session.status !== "running"
                            }
                            className="bg-[#22C55E] hover:bg-[#22C55E]/80 text-black font-semibold text-xs px-4"
                          >
                            Tekshirish
                          </Button>
                        </div>

                        {/* Feedback message */}
                        {flagFeedback && (
                          <div
                            className={`p-3 rounded-lg text-xs flex items-center gap-2 mt-2 ${
                              flagFeedback.correct
                                ? "bg-green-950/40 border border-green-800 text-green-300"
                                : "bg-red-950/40 border border-red-800 text-red-300"
                            }`}
                          >
                            {flagFeedback.correct ? (
                              <ShieldCheck className="w-4 h-4 text-green-400" />
                            ) : (
                              <ShieldAlert className="w-4 h-4 text-red-400" />
                            )}
                            <span>{flagFeedback.message}</span>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <p className="text-xs text-gray-500 py-4">Bu laboratoriya uchun topshiriqlar mavjud emas.</p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
