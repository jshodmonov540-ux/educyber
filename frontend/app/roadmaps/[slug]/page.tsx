"use client";

import React, { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchRoadmapDetail, enrollRoadmapApi, RoadmapDetail } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Compass,
  Layers,
  BookOpen,
  Clock,
  Shield,
  CheckCircle2,
  Lock,
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  ChevronRight,
  Sparkles,
  Award,
  AlertCircle,
} from "lucide-react";

export default function RoadmapDetailPage() {
  const params = useParams();
  const slug = params.slug as string;
  const router = useRouter();
  const { user, accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [expandedStages, setExpandedStages] = useState<Record<string, boolean>>({});

  const {
    data: roadmap,
    isLoading,
    isError,
    error,
  } = useQuery<RoadmapDetail>({
    queryKey: ["roadmap-detail", slug, user?.id],
    queryFn: () => fetchRoadmapDetail(slug, accessToken),
    enabled: !!slug,
  });

  const enrollMutation = useMutation({
    mutationFn: () => enrollRoadmapApi(roadmap!.id, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["roadmap-detail", slug] });
      queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
      queryClient.invalidateQueries({ queryKey: ["user-roadmaps"] });
      router.push(`/student/roadmaps/${roadmap!.id}`);
    },
  });

  const toggleStage = (stageId: string) => {
    setExpandedStages((prev) => ({
      ...prev,
      [stageId]: prev[stageId] !== undefined ? !prev[stageId] : false,
    }));
  };

  const handleEnrollOrContinue = () => {
    if (!user) {
      router.push(`/login?redirect=/roadmaps/${slug}`);
      return;
    }
    if (roadmap?.is_enrolled) {
      router.push(`/student/roadmaps/${roadmap.id}`);
      return;
    }
    enrollMutation.mutate();
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-3">
        <LoadingSpinner size="lg" />
        <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
          Roadmap yuklanmoqda...
        </p>
      </div>
    );
  }

  if (isError || !roadmap) {
    return (
      <div className="max-w-md mx-auto py-16 text-center space-y-4">
        <AlertCircle className="w-12 h-12 text-rose-400 mx-auto" />
        <h2 className="text-lg font-bold text-white">Roadmap topilmadi</h2>
        <p className="text-xs text-slate-400">
          {(error as any)?.message || "Ushbu yo'l xaritasi mavjud emas yoki qoralama holatida."}
        </p>
        <Link href="/roadmaps">
          <Button variant="secondary" className="gap-2 text-xs">
            <ArrowLeft className="w-3.5 h-3.5" /> Barcha roadmaplar
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-16">
      {/* Breadcrumb */}
      <div>
        <Link
          href="/roadmaps"
          className="inline-flex items-center gap-2 text-xs font-medium text-slate-400 hover:text-[#00E5FF] transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Barcha roadmaplar katalogi
        </Link>
      </div>

      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#0B1220] via-[#111827] to-[#171E38] border border-[rgba(0,229,255,0.2)] p-6 md:p-10 shadow-2xl">
        <div className="absolute top-0 right-0 w-96 h-96 bg-[#00E5FF08] rounded-full blur-3xl pointer-events-none" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 items-start relative z-10">
          {/* Main Info */}
          <div className="lg:col-span-2 space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="cyan" className="font-mono text-xs uppercase tracking-wider">
                {roadmap.category}
              </Badge>
              <Badge variant="secondary" className="text-xs capitalize">
                {roadmap.difficulty}
              </Badge>
              {roadmap.is_enrolled && (
                <Badge variant="success" className="gap-1 text-xs">
                  <CheckCircle2 className="w-3 h-3" /> Siz yozilgansiz
                </Badge>
              )}
            </div>

            <h1 className="text-2xl md:text-4xl font-extrabold text-white tracking-tight leading-tight">
              {roadmap.title}
            </h1>

            <p className="text-sm md:text-base text-slate-300 leading-relaxed max-w-3xl">
              {roadmap.description}
            </p>

            {/* Metrics */}
            <div className="flex flex-wrap items-center gap-6 pt-3 text-xs text-slate-300 border-t border-slate-800">
              <div className="flex items-center gap-1.5">
                <Layers className="w-4 h-4 text-[#00E5FF]" />
                <span>{roadmap.stages_count} ta bosqich</span>
              </div>
              <div className="flex items-center gap-1.5">
                <BookOpen className="w-4 h-4 text-[#8B5CF6]" />
                <span>{roadmap.topics_count} ta mavzu</span>
              </div>
              <div className="flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-emerald-400" />
                <span>Taxminan {roadmap.estimated_hours} soatlik dastur</span>
              </div>
            </div>
          </div>

          {/* Action Card */}
          <div className="rounded-2xl bg-[#0F172A]/90 border border-slate-800 p-6 space-y-5 shadow-xl backdrop-blur-md">
            <div>
              <span className="text-xs text-slate-400 block mb-1">O'rganish holati:</span>
              <div className="text-xl font-bold text-white tracking-tight">
                {roadmap.is_enrolled ? "Faol o'rganilmoqda" : "Boshlashga tayyor"}
              </div>
            </div>

            {roadmap.is_enrolled && (
              <div className="space-y-2">
                <div className="flex justify-between text-xs text-slate-300">
                  <span>Mening progressim:</span>
                  <span className="font-bold text-[#00E5FF]">{roadmap.progress_percentage}%</span>
                </div>
                <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                  <div
                    className="bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] h-full rounded-full transition-all duration-500"
                    style={{ width: `${roadmap.progress_percentage}%` }}
                  />
                </div>
              </div>
            )}

            <Button
              onClick={handleEnrollOrContinue}
              disabled={enrollMutation.isPending}
              className="w-full bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] text-black font-bold hover:opacity-90 gap-2 h-11"
            >
              {enrollMutation.isPending ? (
                <LoadingSpinner size="sm" />
              ) : (
                <>
                  <Compass className="w-5 h-5" />
                  {roadmap.is_enrolled ? "Roadmapni davom ettirish" : "Roadmapni boshlash"}
                </>
              )}
            </Button>

            <div className="pt-3 border-t border-slate-800 text-xs text-slate-400 space-y-2">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>Ketma-ket prerequisite nazorati</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>Interaktiv bosqichlar va mavzular</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Learning Objectives & Skills */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {roadmap.learning_objectives && roadmap.learning_objectives.length > 0 && (
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Award className="w-4 h-4 text-[#00E5FF]" /> Nimalarni O'rganasiz?
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2.5">
                {roadmap.learning_objectives.map((obj, i) => (
                  <div key={i} className="flex items-start gap-2.5 text-xs text-slate-200">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                    <span>{obj}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {roadmap.skills_to_acquire && roadmap.skills_to_acquire.length > 0 && (
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-[#8B5CF6]" /> Shakllanadigan Ko'nikmalar
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex flex-wrap gap-2">
                {roadmap.skills_to_acquire.map((skill, i) => (
                  <span
                    key={i}
                    className="px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-800 text-xs font-semibold text-cyan-300"
                  >
                    {skill}
                  </span>
                ))}
              </div>
            </CardContent>
          </Card>
        )}
      </div>

      {/* Roadmap Stages & Topics Overview */}
      <div className="space-y-4">
        <div>
          <h2 className="text-xl font-bold text-white tracking-tight">Roadmap Bosqichlari va Mundarijasi</h2>
          <p className="text-xs text-slate-400">
            Jami {roadmap.stages.length} ta bosqich va {roadmap.topics_count} ta o'quv mavzusi
          </p>
        </div>

        <div className="space-y-4">
          {roadmap.stages.map((stage, sIdx) => {
            const isExpanded = expandedStages[stage.id] ?? true;
            return (
              <Card
                key={stage.id}
                className="border-[rgba(255,255,255,0.06)] bg-[#111827] overflow-hidden"
              >
                <div
                  onClick={() => toggleStage(stage.id)}
                  className="p-4 md:p-5 flex items-center justify-between cursor-pointer hover:bg-slate-800/40 transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-slate-800/80 flex items-center justify-center text-xs font-mono font-bold text-[#00E5FF]">
                      {sIdx + 1}
                    </div>
                    <div>
                      <h3 className="text-sm md:text-base font-bold text-white">
                        {stage.title}
                      </h3>
                      {stage.description && (
                        <p className="text-xs text-slate-400 mt-0.5">{stage.description}</p>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className="text-xs text-slate-400 font-mono">
                      {stage.topics.length} ta mavzu
                    </span>
                    {isExpanded ? (
                      <ChevronDown className="w-4 h-4 text-slate-400" />
                    ) : (
                      <ChevronRight className="w-4 h-4 text-slate-400" />
                    )}
                  </div>
                </div>

                {isExpanded && (
                  <div className="border-t border-slate-800/80 divide-y divide-slate-800/60 bg-slate-950/40">
                    {stage.topics.map((topic, tIdx) => (
                      <div
                        key={topic.id}
                        className="p-3.5 md:p-4 flex items-center justify-between gap-4 hover:bg-slate-900/50 transition-colors"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <span className="text-xs font-mono text-slate-500 w-6 text-right">
                            {sIdx + 1}.{tIdx + 1}
                          </span>
                          <div className="min-w-0">
                            <span className="text-xs md:text-sm font-medium text-slate-200 truncate block">
                              {topic.title}
                            </span>
                            <div className="flex items-center gap-2 mt-0.5">
                              <span className="text-[11px] text-slate-400">
                                {topic.estimated_minutes} daqiqa
                              </span>
                              {topic.prerequisites_count > 0 && (
                                <>
                                  <span className="text-slate-600">•</span>
                                  <span className="text-[11px] text-amber-400">
                                    {topic.prerequisites_count} ta prerequisite talab qilinadi
                                  </span>
                                </>
                              )}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          {topic.is_completed ? (
                            <Badge variant="success" className="text-[11px] py-0.5 gap-1">
                              <CheckCircle2 className="w-3 h-3" /> Bajarildi
                            </Badge>
                          ) : topic.is_unlocked ? (
                            <Badge variant="cyan" className="text-[11px] py-0.5">
                              Ochiq
                            </Badge>
                          ) : (
                            <div className="flex items-center gap-1 text-xs text-slate-500">
                              <Lock className="w-3.5 h-3.5" />
                              <span className="hidden sm:inline">Qulflangan</span>
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      </div>
    </div>
  );
}
