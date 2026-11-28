"use client";

import React, { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchTopicDetail, completeTopicApi, RoadmapTopicDetail } from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Compass,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Clock,
  CheckCircle2,
  Lock,
  FileText,
  Video,
  ExternalLink,
  Code2,
  Terminal,
  Award,
  AlertTriangle,
  PlayCircle,
  Copy,
  Check,
} from "lucide-react";

export default function TopicDetailPage() {
  const params = useParams();
  const roadmapId = params.roadmapId as string;
  const topicId = params.topicId as string;
  const router = useRouter();
  const { user, accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [copiedCodeIndex, setCopiedCodeIndex] = useState<number | null>(null);
  const [completeError, setCompleteError] = useState<string | null>(null);

  const {
    data: topic,
    isLoading,
    isError,
    error,
  } = useQuery<RoadmapTopicDetail>({
    queryKey: ["topic-detail", roadmapId, topicId, user?.id],
    queryFn: () => fetchTopicDetail(roadmapId, topicId, accessToken),
    enabled: !!roadmapId && !!topicId,
  });

  const completeMutation = useMutation({
    mutationFn: () => completeTopicApi(roadmapId, topicId, accessToken!),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["topic-detail", roadmapId, topicId] });
      queryClient.invalidateQueries({ queryKey: ["roadmap-interactive", roadmapId] });
      queryClient.invalidateQueries({ queryKey: ["user-roadmaps"] });
      queryClient.invalidateQueries({ queryKey: ["student-overview"] });
      router.push(`/student/roadmaps/${roadmapId}`);
    },
    onError: (err: any) => {
      setCompleteError(err.message || "Mavzuni yakunlashda xatolik yuz berdi");
    },
  });

  const copyCode = (code: string, idx: number) => {
    navigator.clipboard.writeText(code);
    setCopiedCodeIndex(idx);
    setTimeout(() => setCopiedCodeIndex(null), 2000);
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-3">
        <LoadingSpinner size="lg" />
        <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
          Mavzu materiallari yuklanmoqda...
        </p>
      </div>
    );
  }

  if (isError || !topic) {
    return (
      <div className="max-w-md mx-auto py-16 text-center space-y-4">
        <AlertTriangle className="w-12 h-12 text-rose-400 mx-auto" />
        <h2 className="text-lg font-bold text-white">Mavzu topilmadi</h2>
        <p className="text-xs text-slate-400">
          {(error as any)?.message || "Ushbu mavzu mavjud emas."}
        </p>
        <Link href={`/student/roadmaps/${roadmapId}`}>
          <Button variant="secondary" className="gap-2 text-xs">
            <ArrowLeft className="w-3.5 h-3.5" /> Roadmapga qaytish
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <ProtectedRoute allowedRoles={["student", "instructor", "admin"]}>
      <div className="max-w-4xl mx-auto space-y-8 pb-20">
        {/* Navigation Breadcrumb */}
        <div>
          <Link
            href={`/student/roadmaps/${roadmapId}`}
            className="inline-flex items-center gap-2 text-xs font-medium text-slate-400 hover:text-[#00E5FF] transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Interaktiv Roadmapga qaytish
          </Link>
        </div>

        {/* Header */}
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#0B1220] via-[#111827] to-[#171E38] border border-[rgba(0,229,255,0.2)] p-6 md:p-8 shadow-xl">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="cyan" className="font-mono text-xs">
                O'quv Mavzusi
              </Badge>
              <Badge variant="secondary" className="text-xs">
                {topic.estimated_minutes} daqiqa
              </Badge>
              {topic.is_completed && (
                <Badge variant="success" className="gap-1 text-xs">
                  <CheckCircle2 className="w-3 h-3" /> Bajarilgan
                </Badge>
              )}
            </div>

            <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
              {topic.title}
            </h1>

            <p className="text-sm text-slate-300 leading-relaxed max-w-2xl">
              {topic.description}
            </p>
          </div>
        </div>

        {/* Prerequisites Section */}
        {topic.prerequisites && topic.prerequisites.length > 0 && (
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Lock className="w-4 h-4 text-amber-400" /> Prerequisite (Talab qilinadigan bilimlar)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {topic.prerequisites.map((p, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between p-3 rounded-xl bg-slate-900 border border-slate-800 text-xs"
                  >
                    <span className="font-medium text-slate-200">{p.title}</span>
                    {p.is_completed ? (
                      <span className="text-emerald-400 font-semibold flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Bajarilgan
                      </span>
                    ) : (
                      <span className="text-amber-400 font-semibold flex items-center gap-1">
                        <Lock className="w-3.5 h-3.5" /> Bajarilmagan
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Learning Objectives */}
        {topic.learning_objectives && topic.learning_objectives.length > 0 && (
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Award className="w-4 h-4 text-[#00E5FF]" /> Ushbu mavzudagi asosiy maqsadlar
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {topic.learning_objectives.map((obj, i) => (
                  <div key={i} className="flex items-start gap-2.5 text-xs text-slate-200">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                    <span>{obj}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Learning Resources */}
        <div className="space-y-4">
          <h2 className="text-lg font-bold text-white tracking-tight">O'quv Resurslari va Materiallari</h2>

          {topic.resources.length === 0 ? (
            <div className="p-8 text-center rounded-2xl bg-slate-900/40 border border-slate-800 text-slate-400 text-xs">
              Ushbu mavzu uchun resurslar tayyorlanmoqda.
            </div>
          ) : (
            <div className="space-y-4">
              {topic.resources.map((res, rIdx) => (
                <Card
                  key={res.id}
                  className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-5 space-y-3"
                >
                  <div className="flex items-center justify-between gap-2 border-b border-slate-800 pb-3">
                    <div className="flex items-center gap-2">
                      <Badge variant="cyan" className="text-[10px] uppercase font-mono">
                        {res.resource_type}
                      </Badge>
                      <h3 className="text-sm font-bold text-white">{res.title}</h3>
                    </div>

                    {res.url && (
                      <a
                        href={res.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-[#00E5FF] hover:underline flex items-center gap-1"
                      >
                        Ochish <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>

                  {/* Text / Markdown Content */}
                  {res.content && (
                    <div className="text-xs md:text-sm text-slate-300 leading-relaxed whitespace-pre-wrap font-sans bg-slate-900/40 p-4 rounded-xl border border-slate-800/80">
                      {res.content}
                    </div>
                  )}

                  {/* Linked Course / Lesson Reference */}
                  {res.course_id && (
                    <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 flex items-center justify-between">
                      <div className="flex items-center gap-2 text-xs text-slate-300">
                        <BookOpen className="w-4 h-4 text-[#8B5CF6]" />
                        <span>Platformadagi tegishli kurs va amaliy dars</span>
                      </div>
                      <Link href={`/learn/${res.course_id}${res.lesson_id ? `?lesson=${res.lesson_id}` : ''}`}>
                        <Button size="sm" variant="secondary" className="h-7 text-xs border-slate-700">
                          Kursda ko'rish
                        </Button>
                      </Link>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}
        </div>

        {/* Complete Action Card */}
        {completeError && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs">
            {completeError}
          </div>
        )}

        <div className="p-6 rounded-2xl bg-[#0F172A] border border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div>
            <div className="text-sm font-bold text-white">Mavzuni yakunlash</div>
            <p className="text-xs text-slate-400">
              Materiallarni o'zlashtirgach, mavzuni yakunlang va keyingi mavzularni oching.
            </p>
          </div>

          <Button
            onClick={() => completeMutation.mutate()}
            disabled={completeMutation.isPending || !topic.is_unlocked}
            className={`text-xs font-bold px-6 h-10 gap-2 ${
              topic.is_completed
                ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                : "bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] text-black hover:opacity-90 shadow-lg shadow-[#00E5FF20]"
            }`}
          >
            {completeMutation.isPending ? (
              <LoadingSpinner size="sm" />
            ) : topic.is_completed ? (
              <>
                <CheckCircle2 className="w-4 h-4" /> Bajarildi
              </>
            ) : !topic.is_unlocked ? (
              <>
                <Lock className="w-4 h-4" /> Prerequisite bajarilmagan
              </>
            ) : (
              <>
                <CheckCircle2 className="w-4 h-4" /> Mavzuni yakunlash
              </>
            )}
          </Button>
        </div>
      </div>
    </ProtectedRoute>
  );
}
