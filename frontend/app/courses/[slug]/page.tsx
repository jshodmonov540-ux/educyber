"use client";

import React, { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchCourseDetail, enrollCourseApi, CourseDetail, ModuleItem, LessonSummary } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  BookOpen,
  Clock,
  Layers,
  Shield,
  PlayCircle,
  FileText,
  Code2,
  Terminal,
  HelpCircle,
  Lock,
  Unlock,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ArrowLeft,
  Sparkles,
  Users,
  Award,
  AlertCircle,
  GraduationCap,
} from "lucide-react";

export default function CourseDetailPage() {
  const params = useParams();
  const slug = params.slug as string;
  const router = useRouter();
  const { user, accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [expandedModules, setExpandedModules] = useState<Record<string, boolean>>({});
  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [enrollError, setEnrollError] = useState<string | null>(null);

  const {
    data: course,
    isLoading,
    isError,
    error,
  } = useQuery<CourseDetail>({
    queryKey: ["course-detail", slug, user?.id],
    queryFn: () => fetchCourseDetail(slug, accessToken),
    enabled: !!slug,
  });

  const enrollMutation = useMutation({
    mutationFn: () => enrollCourseApi(course!.id, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["course-detail", slug] });
      queryClient.invalidateQueries({ queryKey: ["student-overview"] });
      queryClient.invalidateQueries({ queryKey: ["courses-catalog"] });
      router.push(`/learn/${course!.id}`);
    },
    onError: (err: any) => {
      setEnrollError(err.message || "Kursga yozilishda xatolik yuz berdi");
    },
  });

  const toggleModule = (moduleId: string) => {
    setExpandedModules((prev) => ({
      ...prev,
      [moduleId]: prev[moduleId] !== undefined ? !prev[moduleId] : false, // default was true
    }));
  };

  const handleEnrollOrContinue = () => {
    if (!user) {
      router.push(`/login?redirect=/courses/${slug}`);
      return;
    }

    if (course?.is_enrolled) {
      router.push(`/learn/${course.id}`);
      return;
    }

    if (course?.access_type === "paid" && course.price > 0) {
      setShowPaymentModal(true);
      return;
    }

    // Free course enrollment
    enrollMutation.mutate();
  };

  const getLessonIcon = (type: string) => {
    switch (type) {
      case "video":
        return <PlayCircle className="w-4 h-4 text-[#00E5FF]" />;
      case "text":
        return <FileText className="w-4 h-4 text-[#8B5CF6]" />;
      case "pdf":
        return <FileText className="w-4 h-4 text-emerald-400" />;
      case "code":
        return <Code2 className="w-4 h-4 text-amber-400" />;
      case "practical":
        return <Terminal className="w-4 h-4 text-rose-400" />;
      case "quiz":
        return <HelpCircle className="w-4 h-4 text-indigo-400" />;
      default:
        return <BookOpen className="w-4 h-4 text-slate-400" />;
    }
  };

  const formatPrice = (price: number, accessType: string) => {
    if (accessType === "free" || price === 0) {
      return "Bepul";
    }
    return `${price.toLocaleString()} UZS`;
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-3">
        <LoadingSpinner size="lg" />
        <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
          Kurs ma'lumotlari yuklanmoqda...
        </p>
      </div>
    );
  }

  if (isError || !course) {
    return (
      <div className="max-w-2xl mx-auto py-16 text-center space-y-4">
        <div className="w-16 h-16 rounded-2xl bg-rose-500/10 border border-rose-500/20 flex items-center justify-center text-rose-400 mx-auto">
          <AlertCircle className="w-8 h-8" />
        </div>
        <h2 className="text-xl font-bold text-white">Kurs topilmadi yoki ruxsat yo'q</h2>
        <p className="text-sm text-slate-400 max-w-md mx-auto">
          {(error as any)?.message || "Ushbu kurs mavjud emas yoki qoralama holatida."}
        </p>
        <Link href="/courses">
          <Button variant="secondary" className="gap-2">
            <ArrowLeft className="w-4 h-4" /> Katalogga qaytish
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-16">
      {/* Navigation Breadcrumb */}
      <div>
        <Link
          href="/courses"
          className="inline-flex items-center gap-2 text-xs font-medium text-slate-400 hover:text-[#00E5FF] transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Barcha kurslar katalogi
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
                {course.category}
              </Badge>
              <Badge variant="secondary" className="text-xs capitalize">
                {course.difficulty}
              </Badge>
              {course.access_type === "free" ? (
                <Badge variant="success" className="text-xs">
                  Bepul kurs
                </Badge>
              ) : (
                <Badge variant="violet" className="text-xs">
                  Pullik kurs
                </Badge>
              )}
              {course.is_enrolled && (
                <Badge variant="cyan" className="gap-1 text-xs">
                  <CheckCircle2 className="w-3 h-3 text-[#00E5FF]" /> Siz ro'yxatdansiz
                </Badge>
              )}
            </div>

            <h1 className="text-2xl md:text-4xl font-extrabold text-white tracking-tight leading-tight">
              {course.title}
            </h1>

            <p className="text-sm md:text-base text-slate-300 leading-relaxed max-w-3xl">
              {course.description}
            </p>

            {/* Metrics */}
            <div className="flex flex-wrap items-center gap-6 pt-3 text-xs text-slate-300 border-t border-slate-800">
              <div className="flex items-center gap-1.5">
                <Layers className="w-4 h-4 text-[#00E5FF]" />
                <span>{course.modules_count} ta modul</span>
              </div>
              <div className="flex items-center gap-1.5">
                <BookOpen className="w-4 h-4 text-[#8B5CF6]" />
                <span>{course.lessons_count} ta dars</span>
              </div>
              <div className="flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-emerald-400" />
                <span>{course.total_duration_minutes} daqiqa jami davomiylik</span>
              </div>
              <div className="flex items-center gap-1.5">
                <Sparkles className="w-4 h-4 text-amber-400" />
                <span>{course.free_preview_lessons_count} ta bepul preview dars</span>
              </div>
            </div>
          </div>

          {/* Action Card */}
          <div className="rounded-2xl bg-[#0F172A]/90 border border-slate-800 p-6 space-y-6 shadow-xl backdrop-blur-md">
            <div>
              <span className="text-xs text-slate-400 block mb-1">Kurs narxi:</span>
              <div className="text-3xl font-extrabold text-white tracking-tight">
                {formatPrice(course.price, course.access_type)}
              </div>
            </div>

            {course.is_enrolled ? (
              <div className="space-y-3">
                <div className="flex justify-between text-xs text-slate-300">
                  <span>Mening progressim:</span>
                  <span className="font-bold text-[#00E5FF]">{course.progress_percentage}%</span>
                </div>
                <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                  <div
                    className="bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] h-full rounded-full transition-all duration-500"
                    style={{ width: `${course.progress_percentage}%` }}
                  />
                </div>
                <Button
                  onClick={handleEnrollOrContinue}
                  className="w-full bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] text-black font-bold hover:opacity-90 gap-2 h-11"
                >
                  <PlayCircle className="w-5 h-5" /> O'qishni davom ettirish
                </Button>
              </div>
            ) : (
              <div className="space-y-3">
                <Button
                  onClick={handleEnrollOrContinue}
                  disabled={enrollMutation.isPending}
                  className="w-full bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] text-black font-bold hover:opacity-90 gap-2 h-11"
                >
                  {enrollMutation.isPending ? (
                    <LoadingSpinner size="sm" />
                  ) : (
                    <>
                      <GraduationCap className="w-5 h-5" />
                      {course.access_type === "free" ? "Kursga bepul yozilish" : "Kursga yozilish"}
                    </>
                  )}
                </Button>

                {enrollError && (
                  <p className="text-xs text-rose-400 bg-rose-500/10 p-2 rounded-lg border border-rose-500/20">
                    {enrollError}
                  </p>
                )}

                <p className="text-[11px] text-slate-400 text-center leading-normal">
                  Dastlabki {course.free_preview_lessons_count} ta darsni ro'yxatdan o'tmasdan ham ko'rib chiqishingiz mumkin.
                </p>
              </div>
            )}

            <div className="pt-4 border-t border-slate-800/80 space-y-2.5 text-xs text-slate-300">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>To'liq amaliy va nazariy kontent</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>Offline guruh a'zolariga to'liq ochiq</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>Yakunlaganda tasdiqlangan sertifikat</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Learning Objectives */}
      {course.learning_objectives && course.learning_objectives.length > 0 && (
        <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
          <CardHeader>
            <CardTitle className="text-lg font-bold text-white flex items-center gap-2">
              <Award className="w-5 h-5 text-[#00E5FF]" /> Nimalarni o'rganasiz?
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {course.learning_objectives.map((obj, i) => (
                <div
                  key={i}
                  className="flex items-start gap-2.5 p-3 rounded-xl bg-slate-900/50 border border-slate-800/80 text-xs text-slate-200"
                >
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  <span>{obj}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Course Curriculum Syllabus */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-bold text-white tracking-tight">Kurs rejasi (Syllabus)</h2>
            <p className="text-xs text-slate-400">
              Jami {course.modules.length} ta modul va {course.lessons_count} ta dars
            </p>
          </div>
        </div>

        {course.modules.length === 0 ? (
          <div className="p-12 text-center rounded-2xl bg-slate-900/40 border border-slate-800 text-slate-400 text-sm">
            Hozircha kursda modullar mavjud emas.
          </div>
        ) : (
          <div className="space-y-4">
            {course.modules.map((moduleItem, mIdx) => {
              const isExpanded = expandedModules[moduleItem.id] ?? true;
              return (
                <Card
                  key={moduleItem.id}
                  className="border-[rgba(255,255,255,0.06)] bg-[#111827] overflow-hidden"
                >
                  {/* Module Header Accordion */}
                  <div
                    onClick={() => toggleModule(moduleItem.id)}
                    className="p-4 md:p-5 flex items-center justify-between cursor-pointer hover:bg-slate-800/40 transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-lg bg-slate-800/80 flex items-center justify-center text-xs font-mono font-bold text-[#00E5FF]">
                        {mIdx + 1}
                      </div>
                      <div>
                        <h3 className="text-sm md:text-base font-bold text-white">
                          {moduleItem.title}
                        </h3>
                        {moduleItem.description && (
                          <p className="text-xs text-slate-400 mt-0.5">{moduleItem.description}</p>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="text-xs text-slate-400 font-mono">
                        {moduleItem.lessons.length} ta dars
                      </span>
                      {isExpanded ? (
                        <ChevronDown className="w-4 h-4 text-slate-400" />
                      ) : (
                        <ChevronRight className="w-4 h-4 text-slate-400" />
                      )}
                    </div>
                  </div>

                  {/* Lessons List inside Module */}
                  {isExpanded && (
                    <div className="border-t border-slate-800/80 divide-y divide-slate-800/60 bg-slate-950/40">
                      {moduleItem.lessons.map((lesson, lIdx) => (
                        <div
                          key={lesson.id}
                          className="p-3.5 md:p-4 flex items-center justify-between gap-4 hover:bg-slate-900/50 transition-colors"
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            <span className="text-xs font-mono text-slate-500 w-6 text-right">
                              {mIdx + 1}.{lIdx + 1}
                            </span>
                            <div className="p-1.5 rounded-md bg-slate-800/80 shrink-0">
                              {getLessonIcon(lesson.lesson_type)}
                            </div>
                            <div className="min-w-0">
                              <span className="text-xs md:text-sm font-medium text-slate-200 truncate block">
                                {lesson.title}
                              </span>
                              <div className="flex items-center gap-2 mt-0.5">
                                <span className="text-[11px] text-slate-400 capitalize">
                                  {lesson.lesson_type}
                                </span>
                                <span className="text-slate-600">•</span>
                                <span className="text-[11px] text-slate-400">
                                  {lesson.duration_minutes} daqiqa
                                </span>
                              </div>
                            </div>
                          </div>

                          <div className="flex items-center gap-3 shrink-0">
                            {lesson.is_completed && (
                              <Badge variant="success" className="gap-1 text-[11px] py-0.5">
                                <CheckCircle2 className="w-3 h-3" /> Bajarilgan
                              </Badge>
                            )}

                            {lesson.is_accessible ? (
                              <div className="flex items-center gap-2">
                                {lesson.is_preview && (
                                  <Badge variant="cyan" className="text-[10px] py-0.5">
                                    Bepul preview
                                  </Badge>
                                )}
                                <Link href={`/learn/${course.id}?lesson=${lesson.id}`}>
                                  <Button
                                    size="sm"
                                    variant="secondary"
                                    className="h-8 text-xs gap-1 border-slate-700 hover:border-[#00E5FF]"
                                  >
                                    <PlayCircle className="w-3.5 h-3.5 text-[#00E5FF]" /> Ko'rish
                                  </Button>
                                </Link>
                              </div>
                            ) : (
                              <div className="flex items-center gap-1.5 text-xs text-slate-500">
                                <Lock className="w-3.5 h-3.5" />
                                <span className="hidden sm:inline">Yopiq dars</span>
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
        )}
      </div>

      {/* Paid / Offline Group Entitlement Modal */}
      {showPaymentModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-lg rounded-2xl bg-[#111827] border border-[rgba(0,229,255,0.3)] p-6 space-y-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-lg font-bold text-white flex items-center gap-2">
                <Shield className="w-5 h-5 text-[#00E5FF]" /> Kursga yozilish va kirish tartibi
              </h3>
              <button
                onClick={() => setShowPaymentModal(false)}
                className="text-slate-400 hover:text-white text-sm"
              >
                ✕
              </button>
            </div>

            <div className="space-y-4 text-xs md:text-sm text-slate-300">
              <p>
                <strong>{course.title}</strong> kursi Personal Cyber Academy'ning to'liq pullik dasturi hisoblanadi.
              </p>

              <div className="p-3.5 rounded-xl bg-slate-900 border border-slate-800 space-y-2">
                <div className="text-white font-semibold">1. Offline guruh talabalari uchun:</div>
                <p className="text-slate-400 text-xs">
                  Akademiyaning rasmiy offline guruhiga qabul qilingan o'quvchilar qo'shimcha to'lovlarsiz to'liq platformaga va ushbu kursga avtomatik tarzda kirish huquqiga ega bo'ladilar. Administrator guruh ro'yxatiga profilingizni biriktirgandan so'ng darslar ochiladi.
                </p>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-900 border border-slate-800 space-y-2">
                <div className="text-white font-semibold">2. Online individual ta'lim uchun:</div>
                <p className="text-slate-400 text-xs">
                  To'lovni amalga oshirish va individual hisobingizni faollashtirish uchun administrator bilan bog'laning. Kurs narxi: <span className="font-bold text-[#00E5FF]">{course.price.toLocaleString()} UZS</span>.
                </p>
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 pt-2">
              <Button
                variant="secondary"
                onClick={() => setShowPaymentModal(false)}
                className="text-xs"
              >
                Yopish
              </Button>
              <Link href={`/learn/${course.id}`}>
                <Button
                  className="bg-[#00E5FF] text-black font-semibold text-xs hover:bg-[#00E5FF]/90"
                >
                  Bepul preview darslarni ko'rish
                </Button>
              </Link>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
