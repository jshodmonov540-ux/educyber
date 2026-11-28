"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchUserRoadmaps, RoadmapSummary } from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Compass,
  ArrowRight,
  Clock,
  Layers,
  BookOpen,
  CheckCircle2,
  Sparkles,
} from "lucide-react";

export default function StudentRoadmapsPage() {
  const { accessToken } = useAuth();

  const {
    data: roadmaps,
    isLoading,
    isError,
    error,
  } = useQuery<RoadmapSummary[]>({
    queryKey: ["user-roadmaps", accessToken],
    queryFn: () => fetchUserRoadmaps(accessToken!),
    enabled: !!accessToken,
  });

  return (
    <ProtectedRoute allowedRoles={["student", "instructor", "admin"]}>
      <div className="max-w-7xl mx-auto space-y-8 pb-16">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Badge variant="cyan" className="font-mono text-xs">
                Mening Ta'lim Yo'lim
              </Badge>
            </div>
            <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
              Mening Faol Roadmaplarim
            </h1>
            <p className="text-xs md:text-sm text-slate-400">
              Siz tanlagan kiberxavfsizlik yo'nalishlari, o'tilgan bosqichlar va joriy o'quv progressi.
            </p>
          </div>

          <Link href="/roadmaps">
            <Button variant="secondary" className="text-xs border-slate-700 hover:border-[#00E5FF] gap-2 h-10">
              <Compass className="w-4 h-4 text-[#00E5FF]" /> Barcha roadmaplar katalogi
            </Button>
          </Link>
        </div>

        {/* Content */}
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
        ) : roadmaps?.length === 0 ? (
          <div className="p-16 text-center rounded-3xl bg-slate-900/40 border border-slate-800 text-slate-400 space-y-4">
            <Compass className="w-14 h-14 text-slate-600 mx-auto" />
            <div className="text-base font-bold text-slate-300">Siz hali birorta roadmapga yozilmadingiz</div>
            <p className="text-xs max-w-md mx-auto">
              O'zingiz qiziqqan kiberxavfsizlik yo'nalishini tanlang va tizimli o'rganishni boshlang.
            </p>
            <Link href="/roadmaps">
              <Button className="bg-[#00E5FF] text-black font-semibold text-xs hover:bg-[#00E5FF]/90">
                Roadmaplarni ko'rish
              </Button>
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {roadmaps?.map((roadmap) => (
              <Card
                key={roadmap.id}
                className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-6 space-y-5 hover:border-[rgba(0,229,255,0.3)] transition-all flex flex-col justify-between"
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant="cyan" className="font-mono text-[11px]">
                      {roadmap.category}
                    </Badge>
                    <Badge variant="secondary" className="text-[11px] capitalize">
                      {roadmap.difficulty}
                    </Badge>
                  </div>

                  <div>
                    <h3 className="text-lg font-bold text-white line-clamp-1">
                      {roadmap.title}
                    </h3>
                    <p className="text-xs text-slate-400 line-clamp-2 mt-1">
                      {roadmap.description}
                    </p>
                  </div>

                  {/* Progress Bar */}
                  <div className="space-y-2 pt-2">
                    <div className="flex justify-between text-xs text-slate-300">
                      <span>Umumiy progress:</span>
                      <span className="font-mono text-[#00E5FF] font-bold">
                        {roadmap.progress_percentage}%
                      </span>
                    </div>
                    <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                      <div
                        className="bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] h-full rounded-full transition-all duration-500"
                        style={{ width: `${roadmap.progress_percentage}%` }}
                      />
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400 pt-2 border-t border-slate-800">
                    <div className="flex items-center gap-1.5">
                      <Layers className="w-3.5 h-3.5 text-[#00E5FF]" />
                      <span>{roadmap.stages_count} bosqich</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <BookOpen className="w-3.5 h-3.5 text-[#8B5CF6]" />
                      <span>{roadmap.topics_count} mavzu</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-emerald-400" />
                      <span>{roadmap.estimated_hours} soat</span>
                    </div>
                  </div>
                </div>

                <div className="pt-4 border-t border-slate-800 flex items-center justify-between">
                  <span className="text-xs text-slate-400">
                    {roadmap.progress_percentage === 100 ? (
                      <span className="text-emerald-400 font-bold flex items-center gap-1">
                        <CheckCircle2 className="w-4 h-4" /> To'liq yakunlangan!
                      </span>
                    ) : (
                      "O'rganish davom etmoqda"
                    )}
                  </span>

                  <Link href={`/student/roadmaps/${roadmap.id}`}>
                    <Button
                      size="sm"
                      className="bg-[#00E5FF] text-black font-semibold text-xs hover:bg-[#00E5FF]/90 gap-1.5 h-9"
                    >
                      Roadmapni ochish <ArrowRight className="w-3.5 h-3.5" />
                    </Button>
                  </Link>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </ProtectedRoute>
  );
}
