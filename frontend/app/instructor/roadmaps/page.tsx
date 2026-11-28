"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchRoadmaps,
  publishRoadmapApi,
  unpublishRoadmapApi,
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
  CheckCircle,
  XCircle,
  Layers,
  BookOpen,
  Clock,
} from "lucide-react";

export default function InstructorRoadmapsPage() {
  const { user, accessToken } = useAuth();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");

  const { data, isLoading, isError, error } = useQuery<{
    items: RoadmapSummary[];
    total: number;
  }>({
    queryKey: ["instructor-roadmaps", search, user?.id],
    queryFn: () =>
      fetchRoadmaps({
        search: search.trim() || undefined,
        instructor_only: true,
        accessToken,
      }),
    enabled: !!accessToken,
  });

  const publishMutation = useMutation({
    mutationFn: (roadmapId: string) => publishRoadmapApi(roadmapId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["instructor-roadmaps"] });
      queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
    },
  });

  const unpublishMutation = useMutation({
    mutationFn: (roadmapId: string) => unpublishRoadmapApi(roadmapId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["instructor-roadmaps"] });
      queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
    },
  });

  return (
    <ProtectedRoute allowedRoles={["instructor", "admin"]}>
      <div className="max-w-7xl mx-auto space-y-8 pb-16">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Badge variant="cyan" className="font-mono text-xs">
                Ustoz Portali
              </Badge>
              <span className="text-xs text-slate-400">Roadmaplar</span>
            </div>
            <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
              Mening Roadmaplarim
            </h1>
            <p className="text-xs md:text-sm text-slate-400">
              O'zingiz yaratgan kasbiy yo'l xaritalari, bosqichlar va mavzularni boshqaring.
            </p>
          </div>

          <Link href="/instructor/roadmaps/create">
            <Button className="bg-[#00E5FF] text-black font-bold hover:bg-[#00E5FF]/90 gap-2 h-10 shadow-lg shadow-[#00E5FF20]">
              <Plus className="w-4 h-4" /> Yangi roadmap qo'shish
            </Button>
          </Link>
        </div>

        <div className="relative w-full md:w-80">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Roadmaplarim ichidan qidirish..."
            className="pl-9 bg-slate-900 border-slate-800 text-xs text-white"
          />
        </div>

        {isLoading ? (
          <div className="flex flex-col items-center justify-center py-20 gap-3">
            <LoadingSpinner size="lg" />
            <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
              Roadmaplaringiz yuklanmoqda...
            </p>
          </div>
        ) : isError ? (
          <div className="p-8 text-center rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs">
            Xatolik: {(error as any)?.message || "Roadmaplarni yuklab bo'lmadi"}
          </div>
        ) : data?.items.length === 0 ? (
          <div className="p-16 text-center rounded-3xl bg-slate-900/40 border border-slate-800 text-slate-400 space-y-3">
            <Compass className="w-12 h-12 text-slate-600 mx-auto" />
            <div className="text-sm font-semibold text-slate-300">Sizda hali roadmaplar mavjud emas</div>
            <p className="text-xs">Yangi roadmap yaratish tugmasini bosib birinchi o'quv yo'nalishingizni belgilang.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data?.items.map((roadmap) => (
              <Card
                key={roadmap.id}
                className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-5 space-y-4 hover:border-[rgba(0,229,255,0.2)] transition-all flex flex-col justify-between"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant="cyan" className="text-[11px] font-mono">
                      {roadmap.category}
                    </Badge>
                    {roadmap.is_published ? (
                      <Badge variant="success" className="text-[11px]">
                        Chop etilgan
                      </Badge>
                    ) : (
                      <Badge variant="warning" className="text-[11px]">
                        Qoralama (Draft)
                      </Badge>
                    )}
                  </div>

                  <h3 className="text-base font-bold text-white line-clamp-1">
                    {roadmap.title}
                  </h3>

                  <p className="text-xs text-slate-400 line-clamp-2">
                    {roadmap.description}
                  </p>

                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400 pt-2 border-t border-slate-800">
                    <div className="flex items-center gap-1">
                      <Layers className="w-3.5 h-3.5 text-[#00E5FF]" />
                      <span>{roadmap.stages_count} bosqich</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <BookOpen className="w-3.5 h-3.5 text-[#8B5CF6]" />
                      <span>{roadmap.topics_count} mavzu</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-emerald-400" />
                      <span>{roadmap.estimated_hours} soat</span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pt-3 border-t border-slate-800">
                  <span className="text-xs font-mono text-slate-500">v{roadmap.version}.0</span>

                  <div className="flex items-center gap-2">
                    <Link href={`/roadmaps/${roadmap.slug}`} target="_blank">
                      <Button size="sm" variant="secondary" className="h-8 text-xs border-slate-700">
                        <Eye className="w-3.5 h-3.5 mr-1 text-[#00E5FF]" /> Ko'rish
                      </Button>
                    </Link>

                    <Link href={`/instructor/roadmaps/${roadmap.id}/edit`}>
                      <Button size="sm" variant="secondary" className="h-8 text-xs border-slate-700 text-amber-400">
                        <Edit className="w-3.5 h-3.5 mr-1" /> Tahrirlash
                      </Button>
                    </Link>

                    {roadmap.is_published ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => unpublishMutation.mutate(roadmap.id)}
                        disabled={unpublishMutation.isPending}
                        className="h-8 text-xs text-amber-400 border-slate-700"
                        title="Qoralamaga qaytarish"
                      >
                        <XCircle className="w-3.5 h-3.5" />
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => publishMutation.mutate(roadmap.id)}
                        disabled={publishMutation.isPending}
                        className="h-8 text-xs text-emerald-400 border-slate-700"
                        title="Chop etish"
                      >
                        <CheckCircle className="w-3.5 h-3.5" />
                      </Button>
                    )}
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
