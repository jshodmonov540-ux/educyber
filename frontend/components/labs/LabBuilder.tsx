"use client";

import React, { useState, useEffect } from "react";
import {
  Layers,
  Terminal,
  FileCode,
  Server,
  Globe,
  Network,
  Flag,
  CheckCircle2,
  AlertTriangle,
  Play,
  Save,
  Download,
  Upload,
  Code2,
  Sliders,
  HelpCircle,
  Eye,
  Shield,
  Trash2,
  Plus,
  RefreshCw
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { validateLabConfigApi } from "@/lib/api";

export interface LabBuilderProps {
  initialConfig?: any;
  labId?: string;
  isSaving?: boolean;
  onSave: (config: any, publishAfterSave?: boolean) => Promise<void>;
  userRole?: string;
}

const DEFAULT_CONFIG = {
  schema_version: "1.0",
  lab: {
    title: "Yangi Laboratoriya",
    slug: "yangi-laboratoriya",
    description: "Laboratoriya tavsifi va amaliy ko'nikmalar.",
    category: "general",
    lab_type: "file_based",
    difficulty: "easy",
    estimated_minutes: 45,
  },
  environment: {
    type: "file_based",
    files: [
      {
        name: "evidence.log",
        description: "Server log fayli",
        size_mb: 1.0,
        mime_type: "text/plain",
        allow_download: true,
      },
    ],
  },
  resources: {
    cpu: 1.0,
    memory_mb: 1024,
    storage_mb: 2048,
    timeout_minutes: 60,
    max_attempts: 10,
    network_access: "isolated",
  },
  tasks: [
    {
      id: "task-1",
      title: "1-vazifa: Log tahlili",
      description: "Berilgan faylni tahlil qiling va qoidabuzarlikni aniqlang.",
      instructions: "auth.log faylidagi eng ko'p xato urinishlar qilgan IP manzilni toping.",
      points: 100,
      difficulty: "easy",
      order: 1,
      time_limit_minutes: 45,
      hints: [
        {
          id: "hint-1",
          text: "grep buyrug'idan foydalanib Failed password satrlarini sanang.",
          cost_points: 10,
          penalty_percent: 10,
        },
      ],
      flags: [
        {
          id: "flag-1",
          flag_value: "FLAG{192.168.1.105}",
          is_case_sensitive: true,
          normalize_whitespace: true,
          points: 100,
          max_attempts: 10,
        },
      ],
    },
  ],
  validation: {
    mode: "flag",
    global_flags: [],
  },
  access: {
    visibility: "public",
    requires_enrollment: false,
  },
  grading: {
    mode: "automatic",
    passing_score: 70,
  },
};

export default function LabBuilder({
  initialConfig,
  labId,
  isSaving = false,
  onSave,
  userRole = "admin",
}: LabBuilderProps) {
  const [mode, setMode] = useState<"visual" | "advanced">("visual");
  const [activeStep, setActiveStep] = useState<number>(1);
  const [config, setConfig] = useState<any>(initialConfig || DEFAULT_CONFIG);
  const [rawText, setRawText] = useState<string>("");
  const [rawFormat, setRawFormat] = useState<"json" | "yaml">("json");
  const [validationErrors, setValidationErrors] = useState<string[]>([]);
  const [isValidating, setIsValidating] = useState<boolean>(false);
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState<boolean>(false);

  // Initialize raw text on mount or config change
  useEffect(() => {
    if (initialConfig) {
      setConfig(initialConfig);
      setRawText(JSON.stringify(initialConfig, null, 2));
    } else {
      setRawText(JSON.stringify(DEFAULT_CONFIG, null, 2));
    }
  }, [initialConfig]);

  // Update unsaved changes tracker
  const handleConfigChange = (newConfig: any) => {
    setConfig(newConfig);
    setRawText(JSON.stringify(newConfig, null, 2));
    setHasUnsavedChanges(true);
  };

  // Switch to Advanced Mode
  const handleSwitchToAdvanced = () => {
    setRawText(JSON.stringify(config, null, 2));
    setMode("advanced");
  };

  // Switch to Visual Mode
  const handleSwitchToVisual = () => {
    try {
      const parsed = JSON.parse(rawText);
      setConfig(parsed);
      setValidationErrors([]);
      setMode("visual");
    } catch (e: any) {
      setValidationErrors([
        "JSON sintaksis xatosi: Visual rejimga o'tishdan oldin JSON xatosini tuzating: " + e.message,
      ]);
    }
  };

  // Lab Type Change handler (resets environment to matching type default)
  const handleLabTypeChange = (newType: string) => {
    const updated = { ...config };
    updated.lab.lab_type = newType;

    if (newType === "file_based") {
      updated.environment = {
        type: "file_based",
        files: [
          {
            name: "capture.pcap",
            description: "Tarmoq paketlari fayli",
            size_mb: 2.5,
            mime_type: "application/vnd.tcpdump.pcap",
            allow_download: true,
          },
        ],
      };
    } else if (newType === "docker") {
      updated.environment = {
        type: "docker",
        image: "cyberacademy/soc-lab:1.0",
        container_name: "soc-container",
        exposed_ports: [80, 22],
        environment_variables: { SEC_MODE: "practice" },
        timeout_minutes: 60,
        cleanup_policy: "delete_on_stop",
      };
    } else if (newType === "vm") {
      updated.environment = {
        type: "vm",
        template_ref: "ubuntu-22.04-soc-base",
        os: "Ubuntu 22.04 LTS",
        cpu_cores: 2,
        ram_mb: 4096,
        disk_gb: 20,
        network_profile: "isolated",
        access_method: "web_terminal",
        timeout_minutes: 90,
        snapshot_policy: "reset_on_stop",
      };
    } else if (newType === "web") {
      updated.environment = {
        type: "web",
        target_name: "Vulnerable Web Portal",
        vulnerabilities: ["SQLi", "XSS"],
        attack_vectors: ["/api/login"],
        scope: ["http://localhost:8080"],
        internal_port: 8080,
      };
    } else if (newType === "network") {
      updated.environment = {
        type: "network",
        topology_type: "lan_dmz",
        hosts: [
          { hostname: "router-01", ip: "192.168.1.1", os: "VyOS", role: "gateway", services: ["ssh", "dns"] },
          { hostname: "target-srv", ip: "192.168.1.10", os: "Linux", role: "server", services: ["http"] },
        ],
        services: [{ port: 80, protocol: "tcp", service_name: "http" }],
        traffic_files: ["capture.pcap"],
      };
    } else if (newType === "ctf") {
      updated.environment = {
        type: "ctf",
        format: "jeopardy",
        challenge_categories: ["crypto", "forensics", "reverse", "web"],
        dynamic_scoring: false,
      };
    }

    handleConfigChange(updated);
  };

  // Validate configuration against backend
  const handleValidate = async () => {
    setIsValidating(true);
    setValidationErrors([]);
    try {
      const token = localStorage.getItem("access_token") || "";
      const currentPayload = mode === "advanced" ? { raw_content: rawText, format: rawFormat } : { config };
      const res = await validateLabConfigApi(currentPayload, token);
      if (res.is_valid) {
        setValidationErrors([]);
        alert("Konfiguratsiya to'liq tasdiqlandi! Xatoliklar topilmadi.");
      } else {
        setValidationErrors(res.errors || ["Noma'lum validatsiya xatosi"]);
      }
    } catch (e: any) {
      setValidationErrors([e.message || "Validatsiya serveri bilan ulanishda xatolik"]);
    } finally {
      setIsValidating(false);
    }
  };

  // Task Management
  const handleAddTask = () => {
    const updated = { ...config };
    const newIndex = (updated.tasks?.length || 0) + 1;
    const newTask = {
      id: `task-${newIndex}`,
      title: `${newIndex}-vazifa: Yangi topshiriq`,
      description: "Vazifa tavsifi.",
      instructions: "Vazifani bajarish bo'yicha ko'rsatma.",
      points: 100,
      difficulty: "easy",
      order: newIndex,
      hints: [],
      flags: [
        {
          id: `flag-${newIndex}`,
          flag_value: `FLAG{secret_${newIndex}}`,
          is_case_sensitive: true,
          normalize_whitespace: true,
          points: 100,
          max_attempts: 10,
        },
      ],
    };
    updated.tasks = [...(updated.tasks || []), newTask];
    handleConfigChange(updated);
  };

  const handleDeleteTask = (index: number) => {
    const updated = { ...config };
    updated.tasks = updated.tasks.filter((_: any, i: number) => i !== index);
    handleConfigChange(updated);
  };

  // Steps definition for Visual Builder
  const steps = [
    { num: 1, label: "Asosiy ma'lumotlar", icon: Sliders },
    { num: 2, label: "Laboratoriya turi", icon: Layers },
    { num: 3, label: "Muhit sozlamalari", icon: Server },
    { num: 4, label: "Resurs cheklovlari", icon: Shield },
    { num: 5, label: "Vazifalar va topshiriqlar", icon: CheckCircle2 },
    { num: 6, label: "Maslahatlar (Hints)", icon: HelpCircle },
    { num: 7, label: "Bayroqlar (Flags)", icon: Flag },
    { num: 8, label: "Baholash tizimi", icon: AwardIcon },
    { num: 9, label: "Kirish huquqi", icon: Globe },
    { num: 10, label: "Ko'rib chiqish (Preview)", icon: Eye },
    { num: 11, label: "Validatsiya", icon: CheckCircle2 },
    { num: 12, label: "Saqlash va E'lon qilish", icon: Save },
  ];

  function AwardIcon(props: any) {
    return <CheckCircle2 {...props} />;
  }

  return (
    <div className="space-y-6">
      {/* Header bar with Mode Toggles and Status */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-[#111827] border border-[#1E293B] p-4 rounded-xl">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-[#00E5FF]/10 text-[#00E5FF]">
            <Terminal className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-bold text-white tracking-wide">
                {config.lab?.title || "Nomsiz laboratoriya"}
              </h2>
              <Badge variant="cyan">{config.lab?.lab_type?.toUpperCase() || "FILE"}</Badge>
              <Badge variant={config.lab?.difficulty === "hard" ? "destructive" : "default"}>
                {config.lab?.difficulty?.toUpperCase() || "EASY"}
              </Badge>
            </div>
            <p className="text-xs text-gray-400 font-mono mt-0.5">
              Slug: {config.lab?.slug} • Versiya: {config.schema_version}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {hasUnsavedChanges && (
            <Badge variant="warning" className="animate-pulse">
              Saqlanmagan o'zgarishlar
            </Badge>
          )}

          {/* Builder Mode Selector */}
          <div className="inline-flex rounded-lg bg-[#0B1220] p-1 border border-[#1E293B]">
            <button
              onClick={() => mode === "advanced" && handleSwitchToVisual()}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-all flex items-center gap-1.5 ${
                mode === "visual"
                  ? "bg-[#00E5FF]/20 text-[#00E5FF] shadow-sm font-semibold"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              <Sliders className="w-3.5 h-3.5" />
              Visual Builder
            </button>
            <button
              onClick={() => mode === "visual" && handleSwitchToAdvanced()}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-all flex items-center gap-1.5 ${
                mode === "advanced"
                  ? "bg-[#8B5CF6]/20 text-[#8B5CF6] shadow-sm font-semibold"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              <Code2 className="w-3.5 h-3.5" />
              Advanced (JSON / YAML)
            </button>
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={handleValidate}
            disabled={isValidating}
            className="border-[#1E293B] text-gray-300 hover:text-white"
          >
            {isValidating ? <RefreshCw className="w-3.5 h-3.5 animate-spin mr-1" /> : <CheckCircle2 className="w-3.5 h-3.5 mr-1 text-[#22C55E]" />}
            Validatsiya
          </Button>

          <Button
            variant="default"
            size="sm"
            onClick={() => onSave(mode === "advanced" ? JSON.parse(rawText) : config, false)}
            disabled={isSaving}
            className="bg-[#00E5FF] text-[#0B1220] hover:bg-[#00E5FF]/90 font-medium"
          >
            <Save className="w-3.5 h-3.5 mr-1" />
            {isSaving ? "Saqlanmoqda..." : "Qoralamani Saqlash"}
          </Button>

          <Button
            variant="secondary"
            size="sm"
            onClick={() => onSave(mode === "advanced" ? JSON.parse(rawText) : config, true)}
            disabled={isSaving}
            className="bg-[#22C55E] text-[#0B1220] hover:bg-[#22C55E]/90 font-medium"
          >
            <Play className="w-3.5 h-3.5 mr-1" />
            E'lon qilish
          </Button>
        </div>
      </div>

      {/* Validation Errors Box */}
      {validationErrors.length > 0 && (
        <div className="bg-[#EF4444]/10 border border-[#EF4444]/30 p-4 rounded-xl text-xs space-y-1">
          <div className="flex items-center gap-2 font-bold text-[#EF4444] text-sm">
            <AlertTriangle className="w-4 h-4" />
            Konfiguratsiyada xatoliklar aniqlandi:
          </div>
          <ul className="list-disc pl-5 space-y-0.5 text-gray-300">
            {validationErrors.map((err, idx) => (
              <li key={idx} className="font-mono">{err}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Mode 1: Visual Builder */}
      {mode === "visual" && (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          {/* Stepper Navigation Sidebar */}
          <div className="lg:col-span-1 space-y-1">
            <div className="p-3 bg-[#111827] border border-[#1E293B] rounded-xl space-y-1">
              <p className="text-[11px] font-semibold text-gray-400 uppercase tracking-wider px-2 py-1">
                Bosqichlar (12 ta)
              </p>
              {steps.map((st) => {
                const Icon = st.icon;
                const isActive = activeStep === st.num;
                return (
                  <button
                    key={st.num}
                    onClick={() => setActiveStep(st.num)}
                    className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-all text-left ${
                      isActive
                        ? "bg-[#00E5FF]/15 text-[#00E5FF] border border-[#00E5FF]/30 font-semibold"
                        : "text-gray-400 hover:text-white hover:bg-[#1E293B]/50"
                    }`}
                  >
                    <span
                      className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] ${
                        isActive ? "bg-[#00E5FF] text-[#0B1220]" : "bg-[#1E293B] text-gray-300"
                      }`}
                    >
                      {st.num}
                    </span>
                    <span className="truncate">{st.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Stepper Content Form Area */}
          <div className="lg:col-span-3 bg-[#111827] border border-[#1E293B] p-6 rounded-xl space-y-6">
            {/* Step 1: Basic Information */}
            {activeStep === 1 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <Sliders className="w-4 h-4 text-[#00E5FF]" /> 1. Asosiy ma'lumotlar
                </h3>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Laboratoriya nomi *</label>
                    <input
                      type="text"
                      value={config.lab?.title || ""}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.lab.title = e.target.value;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-[#00E5FF]"
                      placeholder="Masalan: Linux Log Investigation"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Slug (URL identifikator) *</label>
                    <input
                      type="text"
                      value={config.lab?.slug || ""}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.lab.slug = e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, "-");
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-2 text-sm text-white font-mono focus:outline-none focus:border-[#00E5FF]"
                      placeholder="linux-log-investigation"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-gray-300">Tavsif (Description) *</label>
                  <textarea
                    rows={3}
                    value={config.lab?.description || ""}
                    onChange={(e) => {
                      const updated = { ...config };
                      updated.lab.description = e.target.value;
                      handleConfigChange(updated);
                    }}
                    className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-[#00E5FF]"
                    placeholder="Laboratoriyada qanday ko'nikmalar shakllanadi..."
                  />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Kategoriya</label>
                    <select
                      value={config.lab?.category || "general"}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.lab.category = e.target.value;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-[#00E5FF]"
                    >
                      <option value="forensics">Forensics / Tahlil</option>
                      <option value="web_security">Veb xavfsizlik</option>
                      <option value="network_security">Tarmoq xavfsizligi</option>
                      <option value="reverse_engineering">Reverse Engineering</option>
                      <option value="cryptography">Kriptografiya</option>
                      <option value="binary_exploitation">Binary Exploitation</option>
                      <option value="cloud_security">Cloud Security</option>
                      <option value="general">Umumiy</option>
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Qiyinlik darajasi</label>
                    <select
                      value={config.lab?.difficulty || "easy"}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.lab.difficulty = e.target.value;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-[#00E5FF]"
                    >
                      <option value="beginner">Beginner (Boshlang'ich)</option>
                      <option value="easy">Easy (Oson)</option>
                      <option value="medium">Medium (O'rta)</option>
                      <option value="hard">Hard (Qiyin)</option>
                      <option value="insane">Insane (Ekstremal)</option>
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Kutilgan vaqt (daqiqa)</label>
                    <input
                      type="number"
                      value={config.lab?.estimated_minutes || 45}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.lab.estimated_minutes = parseInt(e.target.value) || 45;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-[#00E5FF]"
                      min={5}
                      max={720}
                    />
                  </div>
                </div>
              </div>
            )}

            {/* Step 2: Lab Type Selection */}
            {activeStep === 2 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <Layers className="w-4 h-4 text-[#00E5FF]" /> 2. Laboratoriya turini tanlang (6 toifa)
                </h3>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                  {[
                    { type: "file_based", title: "File-Based Lab", icon: FileCode, desc: "Log, PCAP, CSV yoki xotira dumplarini yuklab olib tahlil qilish" },
                    { type: "docker", title: "Docker Lab", icon: Server, desc: "Yakkalangan Docker konteyneri (Phase 7 ijro infratuzilmasi uchun deklarativ)" },
                    { type: "vm", title: "Virtual Machine Lab", icon: Terminal, desc: "KVM/Proxmox to'liq VM muhiti (Phase 8 ijro infratuzilmasi uchun)" },
                    { type: "web", title: "Web App Lab", icon: Globe, desc: "OWASP Top 10, SQLi, XSS va zaif veb-ilovalar mashg'ulotlari" },
                    { type: "network", title: "Network Lab", icon: Network, desc: "LAN/DMZ topologiyasi, marshrutlash va paketlar tahlili" },
                    { type: "ctf", title: "CTF Lab", icon: Flag, desc: "Jeopardy yoki topshiriqlar to'plami (bayroq va ball tizimi)" },
                  ].map((item) => {
                    const isSelected = config.lab?.lab_type === item.type;
                    const Icon = item.icon;
                    return (
                      <div
                        key={item.type}
                        onClick={() => handleLabTypeChange(item.type)}
                        className={`p-4 rounded-xl border cursor-pointer transition-all ${
                          isSelected
                            ? "bg-[#00E5FF]/10 border-[#00E5FF] shadow-lg shadow-[#00E5FF]/5"
                            : "bg-[#0B1220] border-[#1E293B] hover:border-gray-600"
                        }`}
                      >
                        <div className="flex items-center gap-2.5 mb-2">
                          <Icon className={`w-5 h-5 ${isSelected ? "text-[#00E5FF]" : "text-gray-400"}`} />
                          <h4 className="text-sm font-semibold text-white">{item.title}</h4>
                        </div>
                        <p className="text-xs text-gray-400 leading-relaxed">{item.desc}</p>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Step 3: Type-Specific Environment Configuration */}
            {activeStep === 3 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <Server className="w-4 h-4 text-[#00E5FF]" /> 3. Muhit konfiguratsiyasi ({config.lab?.lab_type?.toUpperCase()})
                </h3>

                {config.lab?.lab_type === "file_based" && (
                  <div className="space-y-4">
                    <p className="text-xs text-gray-400">
                      O'quvchilar tahlil qilishi uchun taqdim etiladigan fayllar ro'yxatini belgilang:
                    </p>
                    {config.environment?.files?.map((file: any, idx: number) => (
                      <div key={idx} className="bg-[#0B1220] p-3 rounded-lg border border-[#1E293B] grid grid-cols-1 md:grid-cols-4 gap-3 items-center">
                        <div>
                          <label className="text-[10px] text-gray-400">Fayl nomi</label>
                          <input
                            type="text"
                            value={file.name}
                            onChange={(e) => {
                              const updated = { ...config };
                              updated.environment.files[idx].name = e.target.value;
                              handleConfigChange(updated);
                            }}
                            className="w-full bg-[#111827] border border-[#1E293B] rounded px-2 py-1 text-xs text-white"
                          />
                        </div>
                        <div>
                          <label className="text-[10px] text-gray-400">Hajmi (MB)</label>
                          <input
                            type="number"
                            value={file.size_mb}
                            onChange={(e) => {
                              const updated = { ...config };
                              updated.environment.files[idx].size_mb = parseFloat(e.target.value) || 1.0;
                              handleConfigChange(updated);
                            }}
                            className="w-full bg-[#111827] border border-[#1E293B] rounded px-2 py-1 text-xs text-white"
                          />
                        </div>
                        <div>
                          <label className="text-[10px] text-gray-400">Tavsifi</label>
                          <input
                            type="text"
                            value={file.description || ""}
                            onChange={(e) => {
                              const updated = { ...config };
                              updated.environment.files[idx].description = e.target.value;
                              handleConfigChange(updated);
                            }}
                            className="w-full bg-[#111827] border border-[#1E293B] rounded px-2 py-1 text-xs text-white"
                          />
                        </div>
                        <div className="flex items-center gap-2 pt-3">
                          <label className="text-xs text-gray-300 flex items-center gap-1.5 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={file.allow_download}
                              onChange={(e) => {
                                const updated = { ...config };
                                updated.environment.files[idx].allow_download = e.target.checked;
                                handleConfigChange(updated);
                              }}
                            />
                            Yuklab olish
                          </label>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {config.lab?.lab_type === "docker" && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">Container Image *</label>
                      <input
                        type="text"
                        value={config.environment?.image || ""}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.image = e.target.value;
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white font-mono"
                        placeholder="cyberacademy/soc-lab:1.0"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">Ochiq portlar (vergul bilan)</label>
                      <input
                        type="text"
                        value={(config.environment?.exposed_ports || []).join(", ")}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.exposed_ports = e.target.value
                            .split(",")
                            .map((p) => parseInt(p.trim()))
                            .filter((n) => !isNaN(n));
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white font-mono"
                        placeholder="80, 22"
                      />
                    </div>
                  </div>
                )}

                {config.lab?.lab_type === "vm" && (
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">VM Shablon Kodi *</label>
                      <input
                        type="text"
                        value={config.environment?.template_ref || ""}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.template_ref = e.target.value;
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white font-mono"
                        placeholder="ubuntu-22.04-soc-base"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">Operatsion Tizim</label>
                      <input
                        type="text"
                        value={config.environment?.os || "Ubuntu 22.04 LTS"}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.os = e.target.value;
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">Ulanish usuli</label>
                      <select
                        value={config.environment?.access_method || "web_terminal"}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.access_method = e.target.value;
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                      >
                        <option value="web_terminal">Web Terminal (SSH)</option>
                        <option value="rdp">Remote Desktop (RDP)</option>
                        <option value="guacamole">Guacamole Gateway</option>
                      </select>
                    </div>
                  </div>
                )}

                {config.lab?.lab_type === "web" && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">Maqsadli Ilova Nomi</label>
                      <input
                        type="text"
                        value={config.environment?.target_name || ""}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.target_name = e.target.value;
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">Zaifliklar (vergul bilan)</label>
                      <input
                        type="text"
                        value={(config.environment?.vulnerabilities || []).join(", ")}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.vulnerabilities = e.target.value.split(",").map((s) => s.trim());
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                        placeholder="SQLi, XSS, CSRF"
                      />
                    </div>
                  </div>
                )}

                {config.lab?.lab_type === "network" && (
                  <div className="space-y-3">
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">Topologiya Turi</label>
                      <input
                        type="text"
                        value={config.environment?.topology_type || "lan_dmz"}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.topology_type = e.target.value;
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                      />
                    </div>
                  </div>
                )}

                {config.lab?.lab_type === "ctf" && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-gray-300">Format</label>
                      <select
                        value={config.environment?.format || "jeopardy"}
                        onChange={(e) => {
                          const updated = { ...config };
                          updated.environment.format = e.target.value;
                          handleConfigChange(updated);
                        }}
                        className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                      >
                        <option value="jeopardy">Jeopardy</option>
                        <option value="attack_defense">Attack & Defense</option>
                      </select>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Step 4: Resource Limits */}
            {activeStep === 4 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <Shield className="w-4 h-4 text-[#00E5FF]" /> 4. Resurs cheklovlari
                </h3>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">CPU yadrolar (0.25 - 16.0)</label>
                    <input
                      type="number"
                      step="0.25"
                      value={config.resources?.cpu || 1.0}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.resources.cpu = parseFloat(e.target.value) || 1.0;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white font-mono"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">RAM (MB) (128 - 32768)</label>
                    <input
                      type="number"
                      value={config.resources?.memory_mb || 1024}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.resources.memory_mb = parseInt(e.target.value) || 1024;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white font-mono"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Maksimal vaqt (daqiqa)</label>
                    <input
                      type="number"
                      value={config.resources?.timeout_minutes || 60}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.resources.timeout_minutes = parseInt(e.target.value) || 60;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white font-mono"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Maksimal urinishlar soni</label>
                    <input
                      type="number"
                      value={config.resources?.max_attempts || 10}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.resources.max_attempts = parseInt(e.target.value) || 10;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white font-mono"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Tarmoq siyosati (Network Isolation)</label>
                    <select
                      value={config.resources?.network_access || "isolated"}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.resources.network_access = e.target.value;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                    >
                      <option value="none">Tarmoqsiz (None)</option>
                      <option value="isolated">Yakkalangan ichki tarmoq (Isolated)</option>
                      <option value="internal">Ichki laboratoriya tarmog'i (Internal)</option>
                      <option value="internet_restricted">Cheklangan Internet (Internet Restricted)</option>
                    </select>
                  </div>
                </div>
              </div>
            )}

            {/* Step 5: Tasks & Instructions */}
            {activeStep === 5 && (
              <div className="space-y-4">
                <div className="flex items-center justify-between border-b border-[#1E293B] pb-3">
                  <h3 className="text-base font-semibold text-white flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-[#00E5FF]" /> 5. Vazifalar va Ko'rsatmalar
                  </h3>
                  <Button
                    size="sm"
                    onClick={handleAddTask}
                    className="bg-[#00E5FF]/20 text-[#00E5FF] hover:bg-[#00E5FF]/30 text-xs"
                  >
                    <Plus className="w-3.5 h-3.5 mr-1" /> Yangi Vazifa Qo'shish
                  </Button>
                </div>

                <div className="space-y-4">
                  {config.tasks?.map((task: any, idx: number) => (
                    <div key={idx} className="bg-[#0B1220] border border-[#1E293B] p-4 rounded-xl space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-mono font-bold text-[#00E5FF]">{task.id}</span>
                        <button
                          onClick={() => handleDeleteTask(idx)}
                          className="text-red-400 hover:text-red-300 p-1 rounded"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <div className="md:col-span-2 space-y-1">
                          <label className="text-[10px] text-gray-400">Vazifa sarlavhasi</label>
                          <input
                            type="text"
                            value={task.title}
                            onChange={(e) => {
                              const updated = { ...config };
                              updated.tasks[idx].title = e.target.value;
                              handleConfigChange(updated);
                            }}
                            className="w-full bg-[#111827] border border-[#1E293B] rounded px-3 py-1.5 text-xs text-white"
                          />
                        </div>
                        <div className="space-y-1">
                          <label className="text-[10px] text-gray-400">Ballar (Points)</label>
                          <input
                            type="number"
                            value={task.points}
                            onChange={(e) => {
                              const updated = { ...config };
                              updated.tasks[idx].points = parseInt(e.target.value) || 0;
                              handleConfigChange(updated);
                            }}
                            className="w-full bg-[#111827] border border-[#1E293B] rounded px-3 py-1.5 text-xs text-white font-mono"
                          />
                        </div>
                      </div>

                      <div className="space-y-1">
                        <label className="text-[10px] text-gray-400">Ko'rsatma va yo'riqnoma (Instructions)</label>
                        <textarea
                          rows={2}
                          value={task.instructions || ""}
                          onChange={(e) => {
                            const updated = { ...config };
                            updated.tasks[idx].instructions = e.target.value;
                            handleConfigChange(updated);
                          }}
                          className="w-full bg-[#111827] border border-[#1E293B] rounded px-3 py-1.5 text-xs text-white"
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Step 6: Hints */}
            {activeStep === 6 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <HelpCircle className="w-4 h-4 text-[#00E5FF]" /> 6. Maslahatlar (Hints & Penalties)
                </h3>
                {config.tasks?.map((task: any, tIdx: number) => (
                  <div key={tIdx} className="bg-[#0B1220] p-4 rounded-xl border border-[#1E293B] space-y-2">
                    <h4 className="text-xs font-semibold text-gray-300">{task.title}</h4>
                    {task.hints?.map((hint: any, hIdx: number) => (
                      <div key={hIdx} className="grid grid-cols-1 md:grid-cols-3 gap-2">
                        <input
                          type="text"
                          value={hint.text}
                          onChange={(e) => {
                            const updated = { ...config };
                            updated.tasks[tIdx].hints[hIdx].text = e.target.value;
                            handleConfigChange(updated);
                          }}
                          className="md:col-span-2 bg-[#111827] border border-[#1E293B] rounded px-2 py-1 text-xs text-white"
                          placeholder="Maslahat matni"
                        />
                        <input
                          type="number"
                          value={hint.penalty_percent}
                          onChange={(e) => {
                            const updated = { ...config };
                            updated.tasks[tIdx].hints[hIdx].penalty_percent = parseInt(e.target.value) || 0;
                            handleConfigChange(updated);
                          }}
                          className="bg-[#111827] border border-[#1E293B] rounded px-2 py-1 text-xs text-white font-mono"
                          placeholder="Jarima foizi %"
                        />
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}

            {/* Step 7: Flags & Validation */}
            {activeStep === 7 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <Flag className="w-4 h-4 text-[#00E5FF]" /> 7. Bayroqlar (Flags & Secret Validation)
                </h3>
                <p className="text-xs text-gray-400">
                  Bayroq qiymatlari o'quvchilarga yashirin qoladi va faqat server tomonida tekshiriladi.
                </p>

                {config.tasks?.map((task: any, tIdx: number) => (
                  <div key={tIdx} className="bg-[#0B1220] p-4 rounded-xl border border-[#1E293B] space-y-3">
                    <span className="text-xs font-semibold text-gray-300">{task.title}</span>
                    {task.flags?.map((flag: any, fIdx: number) => (
                      <div key={fIdx} className="grid grid-cols-1 md:grid-cols-3 gap-3 items-center">
                        <div className="md:col-span-2 space-y-1">
                          <label className="text-[10px] text-gray-400">Bayroq matni (Maxfiy)</label>
                          <input
                            type="text"
                            value={flag.flag_value || ""}
                            onChange={(e) => {
                              const updated = { ...config };
                              updated.tasks[tIdx].flags[fIdx].flag_value = e.target.value;
                              handleConfigChange(updated);
                            }}
                            className="w-full bg-[#111827] border border-[#1E293B] rounded px-3 py-1.5 text-xs text-white font-mono"
                            placeholder="FLAG{secret_value}"
                          />
                        </div>
                        <div className="space-y-1">
                          <label className="text-[10px] text-gray-400">Katta-kichik harf sezgirligi</label>
                          <label className="flex items-center gap-2 text-xs text-gray-300 cursor-pointer pt-1">
                            <input
                              type="checkbox"
                              checked={flag.is_case_sensitive}
                              onChange={(e) => {
                                const updated = { ...config };
                                updated.tasks[tIdx].flags[fIdx].is_case_sensitive = e.target.checked;
                                handleConfigChange(updated);
                              }}
                            />
                            Case-sensitive
                          </label>
                        </div>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}

            {/* Step 8: Grading */}
            {activeStep === 8 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <CheckCircle2 className="w-4 h-4 text-[#00E5FF]" /> 8. Baholash tizimi (Grading)
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">O'tish bali (Passing score %)</label>
                    <input
                      type="number"
                      value={config.grading?.passing_score || 70}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.grading.passing_score = parseInt(e.target.value) || 70;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white font-mono"
                      min={1}
                      max={100}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Baholash rejimi</label>
                    <select
                      value={config.grading?.mode || "automatic"}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.grading.mode = e.target.value;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                    >
                      <option value="automatic">Avtomatik (Automatic)</option>
                      <option value="flag">Faqat flag asosida</option>
                      <option value="rubric">Qo'lda tekshirish</option>
                    </select>
                  </div>
                </div>
              </div>
            )}

            {/* Step 9: Access & Visibility */}
            {activeStep === 9 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <Globe className="w-4 h-4 text-[#00E5FF]" /> 9. Kirish huquqi va ko'rinish
                </h3>
                <div className="space-y-3">
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-gray-300">Ko'rinish (Visibility)</label>
                    <select
                      value={config.access?.visibility || "public"}
                      onChange={(e) => {
                        const updated = { ...config };
                        updated.access.visibility = e.target.value;
                        handleConfigChange(updated);
                      }}
                      className="w-full bg-[#0B1220] border border-[#1E293B] rounded px-3 py-2 text-xs text-white"
                    >
                      <option value="public">Ochiq (Public) - Katalogda barchaga ko'rinadi</option>
                      <option value="enrolled_only">Faqat a'zo o'quvchilarga</option>
                      <option value="private">Maxfiy (Private)</option>
                    </select>
                  </div>
                </div>
              </div>
            )}

            {/* Step 10: Preview */}
            {activeStep === 10 && (
              <div className="space-y-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2 border-b border-[#1E293B] pb-3">
                  <Eye className="w-4 h-4 text-[#00E5FF]" /> 10. O'quvchi ko'rinishini ko'rib chiqish (Preview)
                </h3>
                <div className="bg-[#0B1220] p-5 rounded-xl border border-[#1E293B] space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="text-lg font-bold text-white">{config.lab?.title}</h4>
                      <p className="text-xs text-gray-400 mt-1">{config.lab?.description}</p>
                    </div>
                    <Badge variant="cyan">{config.lab?.difficulty?.toUpperCase()}</Badge>
                  </div>

                  <div className="border-t border-[#1E293B] pt-4 space-y-3">
                    <h5 className="text-xs font-semibold text-[#00E5FF] uppercase">Amaliy vazifalar</h5>
                    {config.tasks?.map((t: any, idx: number) => (
                      <div key={idx} className="bg-[#111827] p-3 rounded-lg border border-[#1E293B]">
                        <div className="flex items-center justify-between text-xs font-semibold text-white">
                          <span>{t.title}</span>
                          <span className="text-[#00E5FF] font-mono">{t.points} ball</span>
                        </div>
                        <p className="text-xs text-gray-400 mt-1">{t.instructions}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* Step 11: Validation */}
            {activeStep === 11 && (
              <div className="space-y-4 text-center py-6">
                <CheckCircle2 className="w-12 h-12 text-[#22C55E] mx-auto" />
                <h3 className="text-base font-semibold text-white">11. Sxema va xavfsizlik tekshiruvi</h3>
                <p className="text-xs text-gray-400 max-w-md mx-auto">
                  Laboratoriyani nashr qilishdan oldin resurslar, unikal identifikatorlar va muhit mosligini tekshiring.
                </p>
                <Button
                  onClick={handleValidate}
                  disabled={isValidating}
                  className="bg-[#00E5FF] text-[#0B1220] hover:bg-[#00E5FF]/90 font-medium"
                >
                  {isValidating ? "Tekshirilmoqda..." : "Sxemani Tekshirish"}
                </Button>
              </div>
            )}

            {/* Step 12: Save / Publish */}
            {activeStep === 12 && (
              <div className="space-y-4 text-center py-6">
                <Save className="w-12 h-12 text-[#00E5FF] mx-auto" />
                <h3 className="text-base font-semibold text-white">12. Saqlash va E'lon qilish</h3>
                <p className="text-xs text-gray-400 max-w-md mx-auto">
                  Laboratoriyani qoralama (draft) holatida saqlashingiz yoki to'g'ridan-to'g'ri nashr qilishingiz mumkin.
                </p>
                <div className="flex items-center justify-center gap-3 pt-2">
                  <Button
                    variant="outline"
                    onClick={() => onSave(config, false)}
                    disabled={isSaving}
                    className="border-[#1E293B] text-white"
                  >
                    Qoralama sifatida saqlash
                  </Button>
                  <Button
                    onClick={() => onSave(config, true)}
                    disabled={isSaving}
                    className="bg-[#22C55E] text-[#0B1220] hover:bg-[#22C55E]/90 font-medium"
                  >
                    E'lon qilish (Publish)
                  </Button>
                </div>
              </div>
            )}

            {/* Stepper Bottom Controls */}
            <div className="flex items-center justify-between border-t border-[#1E293B] pt-4">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setActiveStep((prev) => Math.max(1, prev - 1))}
                disabled={activeStep === 1}
                className="border-[#1E293B] text-xs"
              >
                Oldingi bosqich
              </Button>
              <span className="text-xs text-gray-400 font-mono">
                Bosqich {activeStep} / 12
              </span>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setActiveStep((prev) => Math.min(12, prev + 1))}
                disabled={activeStep === 12}
                className="border-[#1E293B] text-xs text-[#00E5FF]"
              >
                Keyingi bosqich
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Mode 2: Advanced Builder (JSON / YAML) */}
      {mode === "advanced" && (
        <div className="bg-[#111827] border border-[#1E293B] p-6 rounded-xl space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Code2 className="w-4 h-4 text-[#8B5CF6]" />
              <h3 className="text-sm font-semibold text-white">Advanced Kanonik Konfiguratsiya Muharriri</h3>
              <Badge variant="secondary">Format: {rawFormat.toUpperCase()}</Badge>
            </div>
            <div className="flex items-center gap-2">
              <label className="cursor-pointer">
                <input
                  type="file"
                  accept=".json,.yaml,.yml"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) {
                      const reader = new FileReader();
                      reader.onload = (event) => {
                        const content = event.target?.result as string;
                        if (content) {
                          setRawText(content);
                          setHasUnsavedChanges(true);
                        }
                      };
                      reader.readAsText(file);
                    }
                  }}
                />
                <span className="inline-flex items-center px-3 py-1.5 border border-[#1E293B] rounded-md text-xs font-medium text-gray-300 hover:text-white bg-[#0B1220]">
                  <Upload className="w-3.5 h-3.5 mr-1" /> Import Fayl
                </span>
              </label>
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  const blob = new Blob([rawText], { type: "application/json" });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `${config.lab?.slug || "lab-config"}.${rawFormat}`;
                  a.click();
                }}
                className="border-[#1E293B] text-xs text-gray-300"
              >
                <Download className="w-3.5 h-3.5 mr-1" /> Eksport
              </Button>
            </div>
          </div>

          <p className="text-xs text-gray-400">
            Kanonik Lab Konfiguratsiyasini bevosita JSON ko'rinishida tahrirlang. Tahrirlangan ma'lumotlar Visual Builder bilan to'liq sinxronlashadi.
          </p>

          <textarea
            rows={22}
            value={rawText}
            onChange={(e) => {
              setRawText(e.target.value);
              setHasUnsavedChanges(true);
            }}
            className="w-full bg-[#0B1220] border border-[#1E293B] rounded-xl p-4 text-xs font-mono text-[#00E5FF] leading-relaxed focus:outline-none focus:border-[#8B5CF6]"
            spellCheck={false}
          />
        </div>
      )}
    </div>
  );
}
