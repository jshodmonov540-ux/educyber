"use client";

import React, { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchRoadmapDetail,
  createStageApi,
  createTopicApi,
  addTopicResourceApi,
  addTopicPrerequisiteApi,
  publishRoadmapApi,
  unpublishRoadmapApi,
  RoadmapDetail,
} from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Compass,
  ArrowLeft,
  Plus,
  Trash2,
  Lock,
  Layers,
  BookOpen,
  CheckCircle,
  XCircle,
  FileText,
  Video,
  Link as LinkIcon,
  AlertCircle,
  Eye,
} from "lucide-react";

export default function EditRoadmapPage() {
  const params = useParams();
  const roadmapId = params.roadmapId as string;
  const router = useRouter();
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();

  // Dialog / Form states
  const [showStageModal, setShowStageModal] = useState(false);
  const [newStageTitle, setNewStageTitle] = useState("");
  const [newStageDesc, setNewStageDesc] = useState("");

  const [activeStageIdForTopic, setActiveStageIdForTopic] = useState<string | null>(null);
  const [newTopicTitle, setNewTopicTitle] = useState("");
  const [newTopicSlug, setNewTopicSlug] = useState("");
  const [newTopicDesc, setNewTopicDesc] = useState("");
  const [newTopicMinutes, setNewTopicMinutes] = useState(30);

  const [activeTopicIdForPrereq, setActiveTopicIdForPrereq] = useState<string | null>(null);
  const [selectedPrereqTopicId, setSelectedPrereqTopicId] = useState("");

  const [activeTopicIdForResource, setActiveTopicIdForResource] = useState<string | null>(null);
  const [resourceType, setResourceType] = useState("text");
  const [resourceTitle, setResourceTitle] = useState("");
  const [resourceContent, setResourceContent] = useState("");
  const [resourceUrl, setResourceUrl] = useState("");

  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const {
    data: roadmap,
    isLoading,
    isError,
    error,
  } = useQuery<RoadmapDetail>({
    queryKey: ["admin-roadmap-edit", roadmapId],
    queryFn: () => fetchRoadmapDetail(roadmapId, accessToken),
    enabled: !!roadmapId && !!accessToken,
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["admin-roadmap-edit", roadmapId] });
    queryClient.invalidateQueries({ queryKey: ["admin-roadmaps"] });
    queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
  };

  const createStageMutation = useMutation({
    mutationFn: () =>
      createStageApi(
        roadmapId,
        { title: newStageTitle.trim(), description: newStageDesc.trim() },
        accessToken!
      ),
    onSuccess: () => {
      invalidate();
      setShowStageModal(false);
      setNewStageTitle("");
      setNewStageDesc("");
    },
    onError: (err: any) => setErrorMessage(err.message),
  });

  const createTopicMutation = useMutation({
    mutationFn: () =>
      createTopicApi(
        activeStageIdForTopic!,
        {
          title: newTopicTitle.trim(),
          slug: newTopicSlug.trim(),
          description: newTopicDesc.trim(),
          estimated_minutes: Number(newTopicMinutes),
        },
        accessToken!
      ),
    onSuccess: () => {
      invalidate();
      setActiveStageIdForTopic(null);
      setNewTopicTitle("");
      setNewTopicSlug("");
      setNewTopicDesc("");
    },
    onError: (err: any) => setErrorMessage(err.message),
  });

  const addPrereqMutation = useMutation({
    mutationFn: () =>
      addTopicPrerequisiteApi(
        activeTopicIdForPrereq!,
        selectedPrereqTopicId,
        accessToken!
      ),
    onSuccess: () => {
      invalidate();
      setActiveTopicIdForPrereq(null);
      setSelectedPrereqTopicId("");
    },
    onError: (err: any) => setErrorMessage(err.message),
  });

  const addResourceMutation = useMutation({
    mutationFn: () =>
      addTopicResourceApi(
        activeTopicIdForResource!,
        {
          resource_type: resourceType,
          title: resourceTitle.trim(),
          content: resourceContent.trim() || undefined,
          url: resourceUrl.trim() || undefined,
        },
        accessToken!
      ),
    onSuccess: () => {
      invalidate();
      setActiveTopicIdForResource(null);
      setResourceTitle("");
      setResourceContent("");
      setResourceUrl("");
    },
    onError: (err: any) => setErrorMessage(err.message),
  });

  const publishMutation = useMutation({
    mutationFn: () => publishRoadmapApi(roadmapId, accessToken!),
    onSuccess: () => invalidate(),
  });

  const unpublishMutation = useMutation({
    mutationFn: () => unpublishRoadmapApi(roadmapId, accessToken!),
    onSuccess: () => invalidate(),
  });

  const allTopicsInRoadmap = (roadmap?.stages || []).flatMap((s) => s.topics);

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-3">
        <LoadingSpinner size="lg" />
        <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
          Roadmap tahrirlagich yuklanmoqda...
        </p>
      </div>
    );
  }

  if (isError || !roadmap) {
    return (
      <div className="max-w-md mx-auto py-16 text-center space-y-4">
        <AlertCircle className="w-12 h-12 text-rose-400 mx-auto" />
        <h2 className="text-lg font-bold text-white">Roadmap topilmadi</h2>
        <Link href="/admin/roadmaps">
          <Button variant="secondary" className="gap-2 text-xs">
            <ArrowLeft className="w-3.5 h-3.5" /> Boshqaruvga qaytish
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <ProtectedRoute allowedRoles={["admin", "instructor"]}>
      <div className="max-w-6xl mx-auto space-y-8 pb-20">
        {/* Back Link */}
        <div>
          <Link
            href="/admin/roadmaps"
            className="inline-flex items-center gap-2 text-xs font-medium text-slate-400 hover:text-[#00E5FF] transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Roadmaplar ro'yxatiga qaytish
          </Link>
        </div>

        {/* Header Bar */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-5">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Badge variant="cyan" className="font-mono text-xs">
                {roadmap.category}
              </Badge>
              {roadmap.is_published ? (
                <Badge variant="success" className="text-xs">
                  Chop etilgan
                </Badge>
              ) : (
                <Badge variant="warning" className="text-xs">
                  Qoralama (Draft)
                </Badge>
              )}
              <span className="text-xs text-slate-500 font-mono">v{roadmap.version}.0</span>
            </div>
            <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
              {roadmap.title}
            </h1>
            <p className="text-xs text-slate-400">/{roadmap.slug}</p>
          </div>

          <div className="flex items-center gap-2.5">
            <Link href={`/roadmaps/${roadmap.slug}`} target="_blank">
              <Button size="sm" variant="secondary" className="h-9 text-xs border-slate-700">
                <Eye className="w-3.5 h-3.5 mr-1.5 text-[#00E5FF]" /> Ko'rish
              </Button>
            </Link>

            {roadmap.is_published ? (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => unpublishMutation.mutate()}
                disabled={unpublishMutation.isPending}
                className="h-9 text-xs border-slate-700 text-amber-400"
              >
                <XCircle className="w-3.5 h-3.5 mr-1" /> Qoralamaga olish
              </Button>
            ) : (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => publishMutation.mutate()}
                disabled={publishMutation.isPending}
                className="h-9 text-xs border-slate-700 text-emerald-400"
              >
                <CheckCircle className="w-3.5 h-3.5 mr-1" /> Chop etish
              </Button>
            )}

            <Button
              size="sm"
              onClick={() => setShowStageModal(true)}
              className="bg-[#00E5FF] text-black font-semibold text-xs hover:bg-[#00E5FF]/90 h-9 gap-1 shadow-lg shadow-[#00E5FF20]"
            >
              <Plus className="w-4 h-4" /> Bosqich qo'shish
            </Button>
          </div>
        </div>

        {errorMessage && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs flex items-center justify-between">
            <span>{errorMessage}</span>
            <button onClick={() => setErrorMessage(null)} className="text-white">✕</button>
          </div>
        )}

        {/* Stages Tree */}
        <div className="space-y-6">
          {roadmap.stages.length === 0 ? (
            <div className="p-16 text-center rounded-3xl bg-slate-900/40 border border-slate-800 text-slate-400 space-y-3">
              <Layers className="w-12 h-12 text-slate-600 mx-auto" />
              <div className="text-sm font-semibold text-slate-300">Bosqichlar hali mavjud emas</div>
              <p className="text-xs">Ushbu roadmapga birinchi o'quv bosqichini qo'shing.</p>
              <Button
                size="sm"
                onClick={() => setShowStageModal(true)}
                className="bg-[#00E5FF] text-black font-semibold text-xs mt-2"
              >
                + Birinchi bosqichni qo'shish
              </Button>
            </div>
          ) : (
            roadmap.stages.map((stage, sIdx) => (
              <Card
                key={stage.id}
                className="border-[rgba(255,255,255,0.06)] bg-[#111827] overflow-hidden"
              >
                <div className="p-5 flex items-center justify-between bg-slate-900/60 border-b border-slate-800">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-slate-800 flex items-center justify-center font-mono font-bold text-xs text-[#00E5FF]">
                      {sIdx + 1}
                    </div>
                    <div>
                      <h2 className="text-base font-bold text-white">{stage.title}</h2>
                      {stage.description && (
                        <p className="text-xs text-slate-400 mt-0.5">{stage.description}</p>
                      )}
                    </div>
                  </div>

                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setActiveStageIdForTopic(stage.id);
                      setNewTopicTitle("");
                      setNewTopicSlug("");
                      setNewTopicDesc("");
                    }}
                    className="text-xs border-slate-700 hover:border-[#00E5FF] gap-1 h-8"
                  >
                    <Plus className="w-3.5 h-3.5 text-[#00E5FF]" /> Mavzu qo'shish
                  </Button>
                </div>

                {/* Topics List */}
                <div className="p-5 space-y-3">
                  {stage.topics.length === 0 ? (
                    <div className="text-xs text-slate-500 py-3 text-center">
                      Ushbu bosqichda hali mavzular yo'q.
                    </div>
                  ) : (
                    stage.topics.map((topic, tIdx) => (
                      <div
                        key={topic.id}
                        className="p-3.5 rounded-xl bg-slate-900/50 border border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs"
                      >
                        <div className="space-y-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-slate-500">
                              {sIdx + 1}.{tIdx + 1}
                            </span>
                            <span className="font-bold text-slate-200">{topic.title}</span>
                            <span className="text-slate-500 font-mono text-[11px]">
                              /{topic.slug}
                            </span>
                          </div>
                          <p className="text-slate-400 text-[11px] line-clamp-1">
                            {topic.description}
                          </p>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => {
                              setActiveTopicIdForPrereq(topic.id);
                              setSelectedPrereqTopicId("");
                            }}
                            className="h-7 text-[11px] gap-1 border-slate-700"
                            title="Prerequisite bog'lash"
                          >
                            <Lock className="w-3 h-3 text-amber-400" /> Prerequisite ({topic.prerequisites_count})
                          </Button>

                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => {
                              setActiveTopicIdForResource(topic.id);
                              setResourceTitle("");
                              setResourceContent("");
                              setResourceUrl("");
                            }}
                            className="h-7 text-[11px] gap-1 border-slate-700"
                            title="Resurs qo'shish"
                          >
                            <FileText className="w-3 h-3 text-[#00E5FF]" /> Resurs ({topic.resources_count})
                          </Button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </Card>
            ))
          )}
        </div>

        {/* 1. Modal: Create Stage */}
        {showStageModal && (
          <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
            <div className="w-full max-w-md rounded-2xl bg-[#111827] border border-slate-800 p-6 space-y-4 shadow-2xl">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Layers className="w-4 h-4 text-[#00E5FF]" /> Yangi Bosqich (Stage) Qo'shish
              </h3>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Bosqich nomi</label>
                <Input
                  value={newStageTitle}
                  onChange={(e) => setNewStageTitle(e.target.value)}
                  placeholder="Masalan: Stage 1 — IT & OS Asoslari"
                  className="bg-slate-900 border-slate-800 text-xs text-white"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Tavsif (ixtiyoriy)</label>
                <textarea
                  value={newStageDesc}
                  onChange={(e) => setNewStageDesc(e.target.value)}
                  rows={3}
                  placeholder="Ushbu bosqichda o'rganiladigan asosiy yo'nalishlar..."
                  className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-[#00E5FF]"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setShowStageModal(false)}
                  className="text-xs"
                >
                  Bekor qilish
                </Button>
                <Button
                  size="sm"
                  onClick={() => createStageMutation.mutate()}
                  disabled={createStageMutation.isPending || !newStageTitle.trim()}
                  className="bg-[#00E5FF] text-black font-semibold text-xs hover:bg-[#00E5FF]/90"
                >
                  {createStageMutation.isPending ? <LoadingSpinner size="sm" /> : "Qo'shish"}
                </Button>
              </div>
            </div>
          </div>
        )}

        {/* 2. Modal: Create Topic */}
        {activeStageIdForTopic && (
          <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
            <div className="w-full max-w-md rounded-2xl bg-[#111827] border border-slate-800 p-6 space-y-4 shadow-2xl">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-[#00E5FF]" /> Yangi Mavzu Qo'shish
              </h3>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Mavzu nomi</label>
                <Input
                  value={newTopicTitle}
                  onChange={(e) => {
                    setNewTopicTitle(e.target.value);
                    setNewTopicSlug(
                      e.target.value
                        .toLowerCase()
                        .trim()
                        .replace(/[^\w\s-]/g, "")
                        .replace(/[\s_-]+/g, "-")
                    );
                  }}
                  placeholder="Masalan: Linux File Permissions"
                  className="bg-slate-900 border-slate-800 text-xs text-white"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Slug</label>
                <Input
                  value={newTopicSlug}
                  onChange={(e) => setNewTopicSlug(e.target.value)}
                  className="bg-slate-900 border-slate-800 text-xs text-slate-300 font-mono"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Qisqacha tavsif</label>
                <textarea
                  value={newTopicDesc}
                  onChange={(e) => setNewTopicDesc(e.target.value)}
                  rows={3}
                  placeholder="Mavzu mohiyati..."
                  className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-[#00E5FF]"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Davomiyligi (daqiqa)</label>
                <Input
                  type="number"
                  min={5}
                  value={newTopicMinutes}
                  onChange={(e) => setNewTopicMinutes(Number(e.target.value))}
                  className="bg-slate-900 border-slate-800 text-xs text-white"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setActiveStageIdForTopic(null)}
                  className="text-xs"
                >
                  Bekor qilish
                </Button>
                <Button
                  size="sm"
                  onClick={() => createTopicMutation.mutate()}
                  disabled={createTopicMutation.isPending || !newTopicTitle.trim()}
                  className="bg-[#00E5FF] text-black font-semibold text-xs hover:bg-[#00E5FF]/90"
                >
                  {createTopicMutation.isPending ? <LoadingSpinner size="sm" /> : "Saqlash"}
                </Button>
              </div>
            </div>
          </div>
        )}

        {/* 3. Modal: Add Prerequisite */}
        {activeTopicIdForPrereq && (
          <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
            <div className="w-full max-w-md rounded-2xl bg-[#111827] border border-slate-800 p-6 space-y-4 shadow-2xl">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Lock className="w-4 h-4 text-amber-400" /> Prerequisite Bog'lash
              </h3>
              <p className="text-xs text-slate-400">
                Ushbu mavzuni o'rganishdan avval o'quvchi qaysi mavzuni yakunlagan bo'lishi shart?
              </p>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Prerequisite mavzu</label>
                <select
                  value={selectedPrereqTopicId}
                  onChange={(e) => setSelectedPrereqTopicId(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-[#00E5FF]"
                >
                  <option value="">-- Mavzuni tanlang --</option>
                  {allTopicsInRoadmap
                    .filter((t) => t.id !== activeTopicIdForPrereq)
                    .map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title}
                      </option>
                    ))}
                </select>
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setActiveTopicIdForPrereq(null)}
                  className="text-xs"
                >
                  Bekor qilish
                </Button>
                <Button
                  size="sm"
                  onClick={() => addPrereqMutation.mutate()}
                  disabled={addPrereqMutation.isPending || !selectedPrereqTopicId}
                  className="bg-amber-400 text-black font-semibold text-xs hover:bg-amber-300"
                >
                  {addPrereqMutation.isPending ? <LoadingSpinner size="sm" /> : "Bog'lash"}
                </Button>
              </div>
            </div>
          </div>
        )}

        {/* 4. Modal: Add Resource */}
        {activeTopicIdForResource && (
          <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
            <div className="w-full max-w-lg rounded-2xl bg-[#111827] border border-slate-800 p-6 space-y-4 shadow-2xl">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <FileText className="w-4 h-4 text-[#00E5FF]" /> O'quv Resursi Qo'shish
              </h3>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">Resurs turi</label>
                  <select
                    value={resourceType}
                    onChange={(e) => setResourceType(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white"
                  >
                    <option value="text">Matn / Qo'llanma</option>
                    <option value="doc_link">Hujjat havolasi (Doc Link)</option>
                    <option value="video">Video darslik</option>
                    <option value="pdf">PDF material</option>
                    <option value="code">Kod / Cheat Sheet</option>
                    <option value="practical">Amaliy vazifa</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">Resurs sarlavhasi</label>
                  <Input
                    value={resourceTitle}
                    onChange={(e) => setResourceTitle(e.target.value)}
                    placeholder="Masalan: Splunk Query Cheat Sheet"
                    className="bg-slate-900 border-slate-800 text-xs text-white"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Tashqi URL (ixtiyoriy)</label>
                <Input
                  value={resourceUrl}
                  onChange={(e) => setResourceUrl(e.target.value)}
                  placeholder="https://..."
                  className="bg-slate-900 border-slate-800 text-xs text-white"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Kontent / Ko'rsatma (ixtiyoriy)</label>
                <textarea
                  value={resourceContent}
                  onChange={(e) => setResourceContent(e.target.value)}
                  rows={4}
                  placeholder="Mavzu bo'yicha tushuntirish yoki konspekt..."
                  className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-[#00E5FF]"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setActiveTopicIdForResource(null)}
                  className="text-xs"
                >
                  Bekor qilish
                </Button>
                <Button
                  size="sm"
                  onClick={() => addResourceMutation.mutate()}
                  disabled={addResourceMutation.isPending || !resourceTitle.trim()}
                  className="bg-[#00E5FF] text-black font-semibold text-xs hover:bg-[#00E5FF]/90"
                >
                  {addResourceMutation.isPending ? <LoadingSpinner size="sm" /> : "Qo'shish"}
                </Button>
              </div>
            </div>
          </div>
        )}
      </div>
    </ProtectedRoute>
  );
}
