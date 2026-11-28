"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchRoadmaps,
  publishRoadmapApi,
  unpublishRoadmapApi,
  archiveRoadmapApi,
  deleteRoadmapApi,
  RoadmapSummary,
} from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Compass,
  Plus,
  Search,
  Eye,
  Edit,
  Trash2,
  Archive,
  CheckCircle,
  XCircle,
  Layers,
  BookOpen,
  Clock,
} from "lucide-react";

export default function AdminRoadmapsPage() {
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [filterTab, setFilterTab] = useState<"all" | "published" | "draft" | "archived">("all");
  const [actionError, setActionError] = useState<string | null>(null);

  const queryParams = {
    search: search.trim() || undefined,
    is_published:
      filterTab === "published" ? true : filterTab === "draft" ? false : undefined,
    is_archived:
      filterTab === "archived" ? true : filterTab === "all" ? null : false,
    accessToken,
  };

  const { data, isLoading, isError, error } = useQuery<{
    items: RoadmapSummary[];
    total: number;
  }>({
    queryKey: ["admin-roadmaps", filterTab, search, accessToken],
    queryFn: () => fetchRoadmaps(queryParams),
    enabled: !!accessToken,
  });

  const publishMutation = useMutation({
    mutationFn: (roadmapId: string) => publishRoadmapApi(roadmapId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-roadmaps"] });
      queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
    },
    onError: (err: any) => setActionError(err.message),
  });

  const unpublishMutation = useMutation({
    mutationFn: (roadmapId: string) => unpublishRoadmapApi(roadmapId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-roadmaps"] });
      queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
    },
    onError: (err: any) => setActionError(err.message),
  });

  const archiveMutation = useMutation({
    mutationFn: (roadmapId: string) => archiveRoadmapApi(roadmapId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-roadmaps"] });
      queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
    },
    onError: (err: any) => setActionError(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (roadmapId: string) => deleteRoadmapApi(roadmapId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-roadmaps"] });
      queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
    },
    onError: (err: any) => setActionError(err.message),
  });

  const handleDelete = (roadmapId: string, title: string) => {
    if (confirm(`Haqiqatan ham "${title}" roadmapini o'chirmoqchimisiz?`)) {
      deleteMutation.mutate(roadmapId);
    }
  };

  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <div className="max-w-7xl mx-auto space-y-8 pb-16">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Badge variant="cyan" className="font-mono text-xs">
                Admin Portal
              </Badge>
              <span className="text-xs text-slate-400">Roadmap Engine</span>
            </div>
            <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
              Roadmaplar Boshqaruvi
            </h1>
            <p className="text-xs md:text-sm text-slate-400">
              Platformadagi barcha kasbiy yo'l xaritalari, bosqichlar, mavzular va prerequisite zanjirlari.
            </p>
          </div>

          <Link href="/admin/roadmaps/create">
            <Button className="bg-[#00E5FF] text-black font-bold hover:bg-[#00E5FF]/90 gap-2 h-10 shadow-lg shadow-[#00E5FF20]">
              <Plus className="w-4 h-4" /> Yangi roadmap yaratish
            </Button>
          </Link>
        </div>

        {actionError && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs flex items-center justify-between">
            <span>{actionError}</span>
            <button onClick={() => setActionError(null)} className="text-white">✕</button>
          </div>
        )}

        {/* Filter and Search Bar */}
        <div className="flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-1.5 p-1 rounded-xl bg-slate-900 border border-slate-800 self-start md:self-auto">
            <button
              onClick={() => setFilterTab("all")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filterTab === "all" ? "bg-slate-800 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Barchasi
            </button>
            <button
              onClick={() => setFilterTab("published")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filterTab === "published" ? "bg-slate-800 text-[#00E5FF]" : "text-slate-400 hover:text-white"
              }`}
            >
              Chop etilgan
            </button>
            <button
              onClick={() => setFilterTab("draft")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filterTab === "draft" ? "bg-slate-800 text-amber-400" : "text-slate-400 hover:text-white"
              }`}
            >
              Qoralamalar
            </button>
            <button
              onClick={() => setFilterTab("archived")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filterTab === "archived" ? "bg-slate-800 text-rose-400" : "text-slate-400 hover:text-white"
              }`}
            >
              Arxivlangan
            </button>
          </div>

          <div className="relative w-full md:w-80">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Roadmaplarni qidirish..."
              className="pl-9 bg-slate-900 border-slate-800 text-xs text-white"
            />
          </div>
        </div>

        {/* List of Roadmaps */}
        {isLoading ? (
          <div className="flex flex-col items-center justify-center py-20 gap-3">
            <LoadingSpinner size="lg" />
            <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
              Roadmaplar yuklanmoqda...
            </p>
          </div>
        ) : isError ? (
          <div className="p-8 text-center rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs">
            Xatolik: {(error as any)?.message || "Roadmaplarni yuklab bo'lmadi"}
          </div>
        ) : data?.items.length === 0 ? (
          <div className="p-16 text-center rounded-3xl bg-slate-900/40 border border-slate-800 text-slate-400 space-y-3">
            <Compass className="w-12 h-12 text-slate-600 mx-auto" />
            <div className="text-sm font-semibold text-slate-300">Roadmaplar topilmadi</div>
            <p className="text-xs">Ushbu parametr bo'yicha hech qanday roadmap mavjud emas.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4">
            {data?.items.map((roadmap) => (
              <Card
                key={roadmap.id}
                className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-5 hover:border-[rgba(0,229,255,0.2)] transition-all"
              >
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
                  <div className="space-y-2 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="cyan" className="text-[11px] font-mono">
                        {roadmap.category}
                      </Badge>
                      <Badge variant="secondary" className="text-[11px] capitalize">
                        {roadmap.difficulty}
                      </Badge>
                      {roadmap.is_archived ? (
                        <Badge variant="destructive" className="text-[11px]">
                          Arxivlangan
                        </Badge>
                      ) : roadmap.is_published ? (
                        <Badge variant="success" className="text-[11px]">
                          Chop etilgan
                        </Badge>
                      ) : (
                        <Badge variant="warning" className="text-[11px]">
                          Qoralama (Draft)
                        </Badge>
                      )}
                      <span className="text-xs text-slate-500 font-mono">
                        v{roadmap.version}.0
                      </span>
                    </div>

                    <h3 className="text-base font-bold text-white truncate">
                      {roadmap.title}
                    </h3>

                    <p className="text-xs text-slate-400 line-clamp-2 max-w-2xl">
                      {roadmap.description}
                    </p>

                    <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400 pt-1">
                      <span>{roadmap.stages_count} ta bosqich</span>
                      <span>•</span>
                      <span>{roadmap.topics_count} ta mavzu</span>
                      <span>•</span>
                      <span>{roadmap.estimated_hours} soat</span>
                      <span>•</span>
                      <span className="font-mono text-slate-500">/{roadmap.slug}</span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0 border-t lg:border-t-0 pt-3 lg:pt-0 border-slate-800">
                    <Link href={`/roadmaps/${roadmap.slug}`} target="_blank">
                      <Button
                        size="sm"
                        variant="secondary"
                        className="h-8 text-xs gap-1 border-slate-700"
                        title="Ommaviy ko'rish"
                      >
                        <Eye className="w-3.5 h-3.5 text-[#00E5FF]" /> Ko'rish
                      </Button>
                    </Link>

                    <Link href={`/admin/roadmaps/${roadmap.id}/edit`}>
                      <Button
                        size="sm"
                        variant="secondary"
                        className="h-8 text-xs gap-1 border-slate-700 hover:border-[#00E5FF]"
                        title="Bosqichlar va mavzularni tahrirlash"
                      >
                        <Edit className="w-3.5 h-3.5 text-amber-400" /> Tahrirlash
                      </Button>
                    </Link>

                    {roadmap.is_published ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => unpublishMutation.mutate(roadmap.id)}
                        disabled={unpublishMutation.isPending}
                        className="h-8 text-xs gap-1 border-slate-700 hover:border-amber-400 hover:text-amber-400"
                        title="Qoralamaga qaytarish"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Qoralama
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => publishMutation.mutate(roadmap.id)}
                        disabled={publishMutation.isPending}
                        className="h-8 text-xs gap-1 border-slate-700 hover:border-emerald-400 hover:text-emerald-400"
                        title="Chop etish"
                      >
                        <CheckCircle className="w-3.5 h-3.5" /> Chop etish
                      </Button>
                    )}

                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => archiveMutation.mutate(roadmap.id)}
                      disabled={archiveMutation.isPending}
                      className="h-8 text-xs gap-1 border-slate-700 hover:border-rose-400 hover:text-rose-400"
                      title={roadmap.is_archived ? "Arxivdan chiqarish" : "Arxivlash"}
                    >
                      <Archive className="w-3.5 h-3.5" />
                    </Button>

                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => handleDelete(roadmap.id, roadmap.title)}
                      disabled={deleteMutation.isPending}
                      className="h-8 px-2.5 text-xs"
                      title="O'chirish"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </ProtectedRoute>
  );
}
