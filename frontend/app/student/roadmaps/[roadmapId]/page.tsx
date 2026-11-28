"use client";

import React, { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchRoadmapDetail, RoadmapDetail } from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Compass,
  ArrowLeft,
  ArrowRight,
  Layers,
  BookOpen,
  Clock,
  CheckCircle2,
  Lock,
  PlayCircle,
  HelpCircle,
  Sparkles,
  Award,
} from "lucide-react";

export default function InteractiveRoadmapPage() {
  const params = useParams();
  const roadmapId = params.roadmapId as string;
  const router = useRouter();
  const { user, accessToken } = useAuth();

  const {
    data: roadmap,
    isLoading,
    isError,
    error,
  } = useQuery<RoadmapDetail>({
    queryKey: ["roadmap-interactive", roadmapId, user?.id],
    queryFn: () => fetchRoadmapDetail(roadmapId, accessToken),
    enabled: !!roadmapId,
  });

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-3">
        <LoadingSpinner size="lg" />
        <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
          Interaktiv yo'l xaritasi tayyorlanmoqda...
        </p>
      </div>
    );
  }

  if (isError || !roadmap) {
    return (
      <div className="max-w-md mx-auto py-16 text-center space-y-4">
        <Compass className="w-12 h-12 text-rose-400 mx-auto" />
        <h2 className="text-lg font-bold text-white">Roadmap topilmadi</h2>
        <p className="text-xs text-slate-400">
          {(error as any)?.message || "Roadmap mavjud emas yoki ruxsat berilmagan."}
        </p>
        <Link href="/student/roadmaps">
          <Button variant="secondary" className="gap-2 text-xs">
            <ArrowLeft className="w-3.5 h-3.5" /> Mening roadmaplarimga qaytish
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <ProtectedRoute allowedRoles={["student", "instructor", "admin"]}>
      <div className="max-w-6xl mx-auto space-y-8 pb-20">
        {/* Navigation & Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-5">
          <div className="space-y-1">
            <Link
              href="/student/roadmaps"
              className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-[#00E5FF] transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" /> Mening roadmaplarim
            </Link>
            <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
              {roadmap.title}
            </h1>
            <p className="text-xs text-slate-400">
              {roadmap.category} • {roadmap.stages.length} ta bosqich • {roadmap.topics_count} ta mavzu
            </p>
          </div>

          <div className="hidden sm:flex flex-col items-end gap-1.5">
            <div className="text-xs text-slate-300">
              Umumiy progress: <span className="font-bold text-[#00E5FF] font-mono">{roadmap.progress_percentage}%</span>
            </div>
            <div className="w-48 bg-slate-800 rounded-full h-2 overflow-hidden">
              <div
                className="bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] h-full rounded-full transition-all duration-500"
                style={{ width: `${roadmap.progress_percentage}%` }}
              />
            </div>
          </div>
        </div>

        {/* Stages Path Flow */}
        <div className="space-y-8 relative before:absolute before:inset-0 before:left-6 before:w-0.5 before:bg-slate-800 before:hidden md:before:block">
          {roadmap.stages.map((stage, sIdx) => {
            const isStageCompleted = stage.progress_percentage === 100 && stage.total_topics > 0;
            const isStageActive = stage.completed_topics < stage.total_topics && (sIdx === 0 || roadmap.stages[sIdx - 1]?.completed_topics > 0);

            return (
              <div key={stage.id} className="relative md:pl-16 space-y-4">
                {/* Stage Sequence Marker */}
                <div className="hidden md:flex absolute -left-0.5 top-0 w-12 h-12 rounded-2xl bg-[#0F172A] border-2 border-slate-700 items-center justify-center font-mono font-bold text-sm z-10">
                  {isStageCompleted ? (
                    <CheckCircle2 className="w-6 h-6 text-emerald-400" />
                  ) : (
                    <span className={isStageActive ? "text-[#00E5FF]" : "text-slate-500"}>
                      {sIdx + 1}
                    </span>
                  )}
                </div>

                {/* Stage Header */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-4 rounded-2xl bg-[#111827] border border-slate-800">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="md:hidden font-mono text-xs font-bold text-[#00E5FF]">
                        {sIdx + 1}-bosqich:
                      </span>
                      <h2 className="text-base md:text-lg font-bold text-white">
                        {stage.title}
                      </h2>
                    </div>
                    {stage.description && (
                      <p className="text-xs text-slate-400 mt-0.5">{stage.description}</p>
                    )}
                  </div>

                  <div className="flex items-center gap-3 shrink-0">
                    <span className="text-xs font-mono text-slate-400">
                      {stage.completed_topics}/{stage.total_topics} bajarildi ({stage.progress_percentage}%)
                    </span>
                    <div className="w-20 bg-slate-800 rounded-full h-1.5 overflow-hidden">
                      <div
                        className="bg-[#00E5FF] h-full rounded-full transition-all duration-300"
                        style={{ width: `${stage.progress_percentage}%` }}
                      />
                    </div>
                  </div>
                </div>

                {/* Topics in Stage */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {stage.topics.map((topic, tIdx) => (
                    <Card
                      key={topic.id}
                      className={`p-5 transition-all flex flex-col justify-between ${
                        topic.is_completed
                          ? "bg-slate-900/60 border-emerald-500/30"
                          : topic.is_unlocked
                          ? "bg-[#111827] border-[rgba(0,229,255,0.25)] hover:border-[#00E5FF] shadow-lg shadow-[#00E5FF05]"
                          : "bg-slate-950/60 border-slate-800/80 opacity-60"
                      }`}
                    >
                      <div className="space-y-3">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-mono text-slate-500">
                            Mavzu {sIdx + 1}.{tIdx + 1}
                          </span>
                          {topic.is_completed ? (
                            <Badge variant="success" className="gap-1 text-[11px] py-0.5">
                              <CheckCircle2 className="w-3 h-3" /> Bajarildi
                            </Badge>
                          ) : topic.is_unlocked ? (
                            <Badge variant="cyan" className="text-[11px] py-0.5">
                              Ochiq
                            </Badge>
                          ) : (
                            <Badge variant="neutral" className="gap-1 text-[11px] py-0.5 text-slate-500">
                              <Lock className="w-3 h-3" /> Qulflangan
                            </Badge>
                          )}
                        </div>

                        <h3 className="text-sm font-bold text-white line-clamp-1">
                          {topic.title}
                        </h3>

                        <p className="text-xs text-slate-400 line-clamp-2">
                          {topic.description}
                        </p>

                        <div className="flex items-center gap-3 text-[11px] text-slate-500 pt-2 border-t border-slate-800">
                          <div className="flex items-center gap-1">
                            <Clock className="w-3 h-3 text-slate-400" />
                            <span>{topic.estimated_minutes} daqiqa</span>
                          </div>
                          <span>•</span>
                          <span>{topic.resources_count} ta resurs</span>
                          {topic.prerequisites_count > 0 && (
                            <>
                              <span>•</span>
                              <span className="text-amber-400">
                                {topic.prerequisites_count} ta shart
                              </span>
                            </>
                          )}
                        </div>
                      </div>

                      <div className="pt-4 mt-2">
                        {topic.is_unlocked ? (
                          <Link href={`/student/roadmaps/${roadmap.id}/topics/${topic.id}`}>
                            <Button
                              size="sm"
                              className={`w-full text-xs font-semibold h-8 gap-1 ${
                                topic.is_completed
                                  ? "bg-slate-800 hover:bg-slate-700 text-slate-200"
                                  : "bg-[#00E5FF] hover:bg-[#00E5FF]/90 text-black"
                              }`}
                            >
                              <PlayCircle className="w-3.5 h-3.5" />
                              {topic.is_completed ? "Qayta ko'rish" : "Mavzuni o'rganish"}
                            </Button>
                          </Link>
                        ) : (
                          <div className="p-2 rounded-lg bg-slate-900/40 text-[11px] text-slate-500 flex items-center gap-1.5 justify-center">
                            <Lock className="w-3 h-3" /> Prerequisite mavzularni bajaring
                          </div>
                        )}
                      </div>
                    </Card>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </ProtectedRoute>
  );
}
